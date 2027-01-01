# Architecture

One AI agent does the work. Plain code decides **who** to contact and **when**, the AI decides **why** they left and **what to say**, and the owner decides discounts and sensitive cases.

## The whole system

```mermaid
flowchart TD
    S[Daily schedule<br/>9 am metrics, 10 am audit] --> O
    API[API: POST /run] --> O
    R[Customer reply] --> O
    O[Orchestrator<br/>rules only, no AI]
    O -->|first contact| F[Ready-made message<br/>no AI]
    O -->|everyone else| G[Agent graph<br/>one run per customer]
    O -->|customer has an open case| OW[Owner]
    G --> T[Tools with guardrails]
    F --> T
    T --> DB[(Postgres)]
    T -.->|message_user, approved discounts| MSG[Message to the customer<br/>WhatsApp or SMS, planned]
    MSG -.->|customer writes back| R
    T -->|discounts, complaints, debts| OW
    OW -->|approve, reject, close| DB
    G <-->|progress after every step| CP[(Checkpoints)]
    DB --> M[Metrics: GET /results]
```

Dashed lines are planned. Today, sending is simulated: the message is saved in Postgres, and replies come in through the API. A real WhatsApp or SMS service would be called in one place, `send_message` in `services/messages.py`.

The 9 am job only saves the day's metrics. It does not go through the orchestrator.

## The agent graph

```mermaid
flowchart LR
    A([Start]) --> B[route<br/>load data, apply rules]
    B -->|must not contact| E([End])
    B --> C[think<br/>AI picks one action]
    C --> D[act<br/>run the tool]
    D -->|refused the first time| C
    D -->|done, or passed to owner| E
```

| Step | What it does | Uses AI |
|---|---|---|
| `route` | Loads orders, chat and past decisions. Stops for customers who opted out, were contacted in the last 7 days, or ignored 3 messages | No |
| `think` | Finds the reason and fills in a fixed form: one action and the values it needs | Yes |
| `act` | Runs the chosen tool. If a guardrail refuses, it sends the reason back to `think` once | Only for the message check |

## Actions the agent may take

The AI can choose only these five tools. It never chooses the customer, never writes to the database and never writes a discount number.

| Tool | Result | Main check |
|---|---|---|
| `message_user` | Message sent | No promises, prices, codes, links or payment ids |
| `offer_discount` | Waits for the owner, or is sent if the offer has earned trust | The code is on the approved list |
| `ask_owner` | Opens a case for the owner | The customer really said it, or really has an unpaid order |
| `opt_out_customer` | No more messages | The customer's own words show it |
| `do_nothing` | Decision recorded | None needed |

## How a discount is approved

```mermaid
flowchart TD
    A[AI picks an offer] --> B{Code and message<br/>pass the fixed rules?}
    B -->|no| X[Back to think]
    B -->|yes| C{Owner approved this offer<br/>the last 10 times?}
    C -->|no| W[Waits for the owner]
    C -->|yes, but a spot check is due| W
    C -->|yes| D{AI check passes?}
    D -->|no or no answer| W
    D -->|yes| S[Sent]
    W -->|approve| S
    W -->|reject| N[Not sent, trust lost]
```

Every 5th trusted offer is a spot check for the owner, so the trust can still be lost.

## Data

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    CUSTOMERS ||--o{ MESSAGES : "writes and receives"
    CUSTOMERS ||--o{ ACTIVITIES : "decisions about"
```

| Kind of data | Where | What it is for |
|---|---|---|
| Records | `customers`, `orders` | Who the customer is, what they bought, whether they paid |
| Conversation | `messages` | Everything sent and received |
| Decision history | `activities` | What the agent decided, why, and what the owner answered |
| Document | `data/shop_guide.md` | What the shop allows and how to handle each situation |
| Run state | LangGraph checkpoint tables | Where a crashed run should continue |
| Results | `metrics` | One row per day, to compare over time |

There is no vector database. The shop guide is one short page, so the AI reads all of it every time and nothing can be missed by a search.

## What the AI sees

| Given to the AI | Not given |
|---|---|
| Name, days since the last order, last 5 orders | Phone number |
| Last 10 chat messages | Other customers' data |
| Its last 5 decisions for this customer | Churn and recovery numbers |
| The shop guide and the rules | Database access |
| Which actions worked before, once tried 10 times | |
| Why its first answer was refused, on a second try | |

## When something goes wrong

| Problem | What happens |
|---|---|
| A guardrail refuses the answer | The second model tries once, then the owner decides |
| The AI form is filled in wrongly | The second model is asked |
| The message check gives no answer | Nothing is sent, and a later audit tries again |
| One customer's run crashes | The others continue, and the next audit that day resumes it |
| Crash just after sending | The saved activity shows it was sent, so it is not sent again |
| An audit and a reply arrive together | One waits for the other |
| Two audits start together | The second is turned away |
| Two approvals of the same discount | The first one counts, the second is refused |

## Main design choices

| Choice | Reason |
|---|---|
| Rule-based orchestrator | Choosing customers is date arithmetic. Rules are free, testable and always give the same answer |
| One agent | There is one job, so more agents would add cost without adding skill |
| Guardrails inside the tools | No path can reach the customer without passing them |
| Approval saved in the database, not a paused graph | The owner may answer days later, and no run has to stay open |
| Same-day resume only | Continuing on old data could send the wrong message |
| At most 20 customers per audit, 3 at a time | Keeps the cost and the load predictable |

## Folders

| Folder | Contents |
|---|---|
| `app.py`, `api/` | App start, daily schedule and endpoints |
| `workflow/` | Orchestrator, graph and ready-made messages |
| `nodes/` | `route`, `think`, `act` |
| `tools/` | The five actions |
| `guardrails/` | Safety rules, AI prompts and earned trust |
| `services/` | Database reads and writes, and metrics |
| `schema/` | Tables and graph state |
| `core/` | Database, checkpointer and AI model connections |
| `evals/` | Test cases, scoring rules and results |
| `scripts/`, `data/` | Setup scripts, demo data and the shop guide |

## Known limits

- Sending is simulated, and the endpoints have no login.
- The app must run as one process, because the locks and the schedule live inside it.
- The opt-out check reads only English, Hinglish and some Hindi. Other languages go to the owner.
- After a crash, work resumes in the next audit that day, not as soon as the app restarts.
