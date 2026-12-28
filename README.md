# hotel-support-agent

A front desk agent for **Canal House, a fictional hotel**: it answers policy questions from the
hotel's own documents, quotes rooms, books them and passes to a person what it should not decide.
Python with tool use and no agent framework: the loop is short enough to read.
Runs on Claude, Google Gemini or OpenCode (Zen or Go).

```
pip install -r requirements.txt
python -m hotel --provider gemini
```

| `--provider` | Key in the environment | Default model |
|---|---|---|
| `claude` (default) | `ant auth login` or `ANTHROPIC_API_KEY` | `claude-opus-5-6` |
| `gemini` | `GEMINI_API_KEY` | `gemini-3.8-flash` |
| `opencode` (Zen) | `OPENCODE_API_KEY` | `glm-5.3-flash` |
| `opencode-go` | `OPENCODE_API_KEY` | `glm-5.3-flash` |

Use `--model` to pick another one. Calls are billed by the provider you choose.

```mermaid
flowchart LR
  G[Guest] --> A[Agent loop]
  A --> M[Claude / Gemini / OpenCode]
  M --> T{Tool}
  T --> S[search_policies · BM25]
  T --> C[check_availability]
  T --> B[create_booking]
  T --> H[handoff_to_human]
  B --> Y{Guest confirms?}
  Y -->|yes| K[(Booking)]
```

## Decisions worth a look
- **The model cannot book on its own.** The program asks the guest, outside the conversation.
- **Rules live in code, not in the prompt:** capacity, dates, overbooking, quote before booking.
- **The loop is bounded.** A refusal, a cut-off answer or 8 steps ends with a human.
- **Tool errors go back to the model** so it can correct itself.

## How it is checked
| What | Command | Needs a key | In CI |
|---|---|---|---|
| Tools and loop, with a scripted stand-in for the model | `python -m unittest` | no | yes |
| Questions reaching the right document section (8 of 9) | `python -m evals.retrieval` | no | yes |
| The real model choosing the right action, 6 cases | `python -m evals.behaviour --provider gemini` | yes | no |

**Status: the agent has not been run against the real model yet**, so the last row has no result.
The known retrieval miss: "leave the room later on my last day" finds cancellation, not late check-out,
because the words do not overlap.

## Next
- Run the behaviour eval, record the score and fix what fails.
- Try embeddings for retrieval and compare on the same questions.
- A web endpoint and deployment to Azure. Bookings are in memory until then.

Written with AI help. All hotel data is invented.
