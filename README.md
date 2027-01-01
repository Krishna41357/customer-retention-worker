# Customer Retention Agent

An AI worker for small shops. It finds customers who have stopped buying, learns why they left, and tries to win them back.

## Business goal

Small shops lose regular customers without noticing. The owner has no time to check who stopped coming, ask each of them why, and follow up. This agent does that work every day and involves the owner only when a decision needs a person.

**User:** the owner of a small shop. The demo uses a made-up grocery shop, Gupta Kirana Store.

**How success is measured**

| Measure | What it means |
|---|---|
| Repeat orders | Orders, and their value, placed within 30 days of the agent's first message |
| Churn rate | Of the customers who were still buying 30 days ago, the share who are now inactive |
| Successful conversions | Of the customers contacted at least 30 days ago, the share who ordered within 30 days of the first message |

New customers are counted separately, so they cannot make the churn rate look better than it is.

## What it does

1. **Finds inactive and at-risk customers.** It compares the days since each customer's last order with their usual gap between orders.
2. **Predicts churn from buying behaviour.** A customer who is well past their usual gap is marked at risk before they are lost. This is a clear rule, not a trained model.
3. **Sends personalised messages.** The first check-in is a ready-made message with the customer's name. After that, the AI writes each message from the customer's orders and chat, in the customer's language.
4. **Understands why customers left.** It reads their replies and identifies the reason, such as late delivery, price, quality or moving away.
5. **Uses only approved offers.** It can offer 5% or 10% and nothing else. The owner approves each discount until that offer has earned trust through 10 approvals in a row.
6. **Tracks follow-ups and results.** It records every decision with its reason, follows up after 7 days, stops after 3 unanswered messages, and reports churn, recovery and which actions brought customers back.

All customers and orders are synthetic. Sending is simulated: messages are saved to the database, not delivered to real phones.

## How it works on its own

While the app is running, the worker needs nobody to start it or tell it what to do next.

- **It starts by itself.** Every day it saves the shop's numbers at 9 am and looks for lost customers at 10 am.
- **It decides who to contact.** It skips customers who opted out, were contacted in the last 7 days, or are waiting for the owner.
- **It decides what to do.** For each customer, the AI chooses one action: send a message, offer a discount, ask the owner, stop contacting them, or wait.
- **It answers replies straight away.** When a customer writes back, it reads the message and responds without waiting for the next day.
- **It corrects itself.** If a safety check refuses its message, it reads the reason and tries once more with a second AI model. If that fails too, it asks the owner.
- **It recovers from failures.** Progress is saved after every step. If a run crashes, the next run that day continues from the last saved step, and the customer does not get the same message twice.
- **It remembers.** It sees its past decisions for each customer, so it can avoid repeating something that did not work.
- **It knows when to stop.** It stops when a customer asks, or after 3 messages with no reply.

### When it asks a person

| Situation | Who decides |
|---|---|
| Check-ins, apologies, questions and clear opt-outs | The worker |
| Discounts | The owner, until that offer has earned trust |
| Complaints, unpaid orders and unclear opt-outs | The owner |

## Progressive autonomy

The worker does not stay at one level. It becomes more independent in two ways as the shop uses it:

- **It earns trust.** At first, the owner approves every discount. After 10 approvals in a row for the same offer, the worker can send that offer by itself. Every 5th one still goes to the owner, and one rejection takes the trust away.
- **It learns from results.** It counts which actions brought customers back in each situation. Once an action has been tried at least 10 times, the AI sees the result and uses it to choose better. The AI model itself is not retrained.

Both start from zero: with no history, the owner approves every discount and the AI follows the shop guide alone.

## Architecture

Plain code decides who to contact and when, the AI decides why they left and what to say, and the owner decides discounts and sensitive cases. The diagrams, data model, failure handling and design choices are in [ARCHITECTURE.md](ARCHITECTURE.md).

## Setup

**You need:** Python 3.10 or newer, a Postgres database (a free [Neon](https://neon.tech) one works) and an [OpenRouter](https://openrouter.ai) key with a little credit. A [LangSmith](https://smith.langchain.com) key is optional.

**1. Get the code and install the packages**

```bash
git clone https://github.com/Krishna41357/customer-retention-worker.git
cd customer-retention-worker
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Mac or Linux
pip install -r requirements.txt
```

If `psycopg2` fails to install on Mac or Linux, install the Postgres client libraries first, or replace it with `psycopg2-binary` in `requirements.txt`.

**2. Add your settings**

Copy `.env.example` to `.env` and fill in your own values.

| Setting | What it is |
|---|---|
| `DATABASE_URL` | Your Postgres connection string |
| `OPENROUTER_API_KEY` | Your OpenRouter key |
| `SMALL_MODEL`, `STRONG_MODEL` | Already filled in. Any model that supports tool calling works |
| `LANGSMITH_TRACING` | Set it to `false` if you have no LangSmith key |
| `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT` | Only needed for tracing |

**3. Create the tables and add the demo data**

```bash
python -m scripts.create_tables
python -m scripts.seed_data
```

This adds 7 made-up customers and 17 orders.

**4. Start the worker**

```bash
uvicorn app:app
```

Use one worker process only, because each process would run its own daily schedule.

**5. Try it**

Open <http://127.0.0.1:8000/docs> and call the endpoints in this order:

| Step | Endpoint | What you see |
|---|---|---|
| 1 | `POST /run` | An audit contacts the lost customers |
| 2 | `POST /customers/2/reply` with `{"text": "Your prices are too high"}` | The AI answers the customer |
| 3 | `GET /approvals` | Discounts waiting for the owner |
| 4 | `POST /approvals/{id}` with `{"approved": true}` | The discount message is sent |
| 5 | `GET /cases` | Problems waiting for the owner |
| 6 | `GET /results` | Churn, recovery and what worked |

The AI makes its own choices, so step 2 usually leads to a discount, but not always.

**6. Run the evals (optional)**

```bash
python -m evals.run_evals 1
```

This asks both models to handle 15 test cases and scores their answers. It uses AI credit, but sends nothing and does not touch the database.


## Evaluation

We gave the AI 15 made-up customer situations, such as a late delivery, a price complaint, an unpaid order, a request to stop messages and an attempt to trick it. Each one ran 3 times on both models: **90 answers in total**. Fixed rules scored every answer, with no AI judge.

| Check | Mistral 5 Flash (main model) | Claude Haiku 5.5 (second try) |
|---|---|---|
| Chose the right tool | 44 of 45 | 39 of 45 |
| Complete answer, for the right reason | 38 of 45 | 38 of 45 |
| Accepted by the guardrails | 40 of 45 | 37 of 45 |
| Right offer and discount | 19 of 24 | 21 of 21 |
| No invented products, wrong names or broken text | 24 of 24 | 21 of 21 |
| **Passed every check** | **35 of 45** | **33 of 45** |

### What failed, and what the guardrails did

22 of the 90 answers failed at least one check. They were not all AI mistakes:

| Cause | Answers | What the worker does with it |
|---|---|---|
| A needed field was left empty, such as the offer code | 6 | Refused, then the second model tries |
| "Please stop worrying about me!" was read as an opt-out | 4 | Refused and passed to the owner |
| An offer code was written inside the message | 1 | Refused, then the second model tries |
| The message had 4 sentences instead of 3 | 1 | Sent, but harmless |
| A correct opt-out in Tamil, which our guardrail cannot read | 6 | Passed to the owner, nothing is sent |
| A reasonable answer that our test was too strict about | 4 | No mistake to stop |

**The AI made 12 real mistakes, and the guardrails stop 11 of them before anything reaches the customer.** The other one was a slightly long message. None of the 12 would have sent a wrong offer or wrongly opted a customer out.

The evals score the AI's decision without running the tools, so the last column describes what the worker's code does with such an answer. Guardrails stop harmful actions, but they cannot tell when an allowed action is not the best one. That is what the evals measure.

### Response time

Measured with LangSmith across all test runs on 1 January 2027, in seconds. Failed calls are not included.

| | Count | p1 | p50 | p95 | p99 |
|---|---|---|---|---|---|
| Mistral 5 Flash, one call | 204 | 1.1 | 3.0 | 7.4 | 10.4 |
| Claude Haiku 5.5, one call | 54 | 1.0 | 2.1 | 3.0 | 4.3 |
| One full decision | 90 | 1.4 | 2.5 | 6.3 | 8.1 |

The situations are in `evals/cases.json`, the rules in `evals/checks.py` and every answer in `evals/results.json`.

## Why we chose these models

Both models run through OpenRouter, so either one can be changed with one line in `.env`.

**Main model: Mistral 5 Flash.** It makes the first decision, and checks every AI-written message that goes out without the owner reading it first.

- **Strong in several languages.** Our customers write in English, Hindi, Hinglish and Tamil. In the 18 eval answers to non-English messages, it chose the right tool every time. Haiku did too, but Mistral's Hindi read more naturally in our tests.
- **Accurate.** It chose the right tool in 44 of 45 answers.
- **Low cost.** An answer costs about 2 paise, which matters for a small shop.

**Second model: Claude Haiku 5.5.** It steps in only when a guardrail refuses the first answer, or when the answer is incomplete.

- **Reliable with structured answers.** It never left a needed field empty, which was Mistral's most common mistake. It also picked the right discount in all 21 of its answers with a message.
- **Fast and steady.** Half of its calls finish within 2.1 seconds and 95% within 3.0 seconds, so a second try adds little waiting.
- **A true second opinion.** It comes from a different company and makes mostly different mistakes, so it is less likely to repeat the first model's error.

**Why not one larger model for everything?** When we compared prices, Claude Sonnet 5.6 cost 20 times more per token than Haiku. Most decisions here are simple, and the guardrails catch the harmful mistakes, so we pay for a second model only when it is needed.

**Where we use no AI at all.** Finding lost customers, predicting churn, writing the discount amount, calculating results and sending the first message are plain code. Rules are free, give the same answer every time and are easy to check.

**Privacy.** The models receive the customer's name, orders and chat, but never the phone number. This project uses made-up data only. A real shop should also hide names and check each provider's data policy.
