# Wallets module

Every user gets one wallet at registration (`auth/service.py`). This module shows the wallet, moves money in and out
of it, and freezes, pays out or returns task budgets. All amounts are integer kopecks.

## Two pots

| Column | Meaning |
|---|---|
| `balance` | money the user can spend or withdraw |
| `frozen` | money locked for tasks in progress |

They are separate. The user's total is `balance + frozen`. Frozen money can't be withdrawn.

`frozen` is one number for all of a client's tasks. Which task owns which part is known only from the `transactions`
table.

## Transaction types

| Type | Wallet | balance | frozen |
|---|---|---|---|
| `deposit` | own | + | |
| `withdrawal` | own | - | |
| `hold` | client | - | + |
| `release` | client | | - |
| `payout` | freelancer | + | |
| `refund` | client | + | - |

`amount` is always positive, the type gives the direction. `balance_after` and `frozen_after` store the wallet right
after the operation, so the history can be checked row by row.

## Files

| File | What it does |
|---|---|
| `models.py` | tables, not changed, no migration needed |
| `schemas.py` | `AmountRequest` (1 to 99999999 kopecks, extra fields refused), `WalletRead`, `TransactionRead` |
| `service.py` | all the logic |
| `router.py` | endpoints, only calls the service |

`WalletRead` doesn't have `updated_at` on purpose. `onupdate=func.now()` expires that field after an UPDATE, and
reading an expired field in async SQLAlchemy raises `MissingGreenlet`.

## Helpers in service.py

**`_lock_wallet`** selects the wallet with `FOR UPDATE`. A second request for the same wallet waits until the first one
commits. `populate_existing` makes SQLAlchemy overwrite a wallet that was loaded earlier in the same session. Without
it the row would be locked but the Python object would keep the old balance. 404 if there is no wallet. An admin
created by hand has none.

**`_add_transaction`** adds the history row. Call it after the wallet is changed, because it saves the new values.

**`_held_amount`** returns how much is still frozen for one task: holds minus releases minus refunds. Call it only after
`_lock_wallet`, otherwise another request can change the answer.

## Functions that commit

**`get_wallet`**, **`get_transactions`** only read, without a lock. Transactions are sorted by `id`, not `created_at`:
PostgreSQL `now()` is the start of the DB transaction, so a request that waited for a lock can have an older time than
the row before it.

**`deposit`**, **`withdraw`** lock, change, log and commit. `withdraw` checks the balance after the lock and gives 402
if it's too small.

## Functions that don't commit

`hold`, `release` and `refund` leave the commit to the caller. The task status and the money have to be saved in one DB
transaction. If anything fails before the commit, neither is saved.

| Function | What it does | Errors |
|---|---|---|
| `hold` | client `balance` to `frozen`, amount is `task.budget` | 409 already frozen, 402 not enough money |
| `release` | client `frozen` to freelancer `balance` | 409 no freelancer, 409 nothing frozen |
| `refund` | client `frozen` back to `balance` | 409 nothing frozen |

`release` and `refund` use the amount from `_held_amount`, not `task.budget`:

- a second release of task A can't spend money frozen for task B
- changing the budget later doesn't change what is paid
- a cancelled task that was opened again can be held again

`release` locks two wallets, always the smaller `user_id` first. If two requests locked the same two wallets in opposite
order, each would wait for the other forever (deadlock).

## How tasks should use it

| Status change | Call |
|---|---|
| `open` to `in_progress` | `hold` |
| `submitted` to `completed` | `release` |
| `in_progress` to `cancelled` | `refund` |
| `disputed` to `cancelled` | `refund` |
| all others | nothing |

The caller should do these steps in this order:

1. Select the task with `with_for_update()` and `populate_existing`. Without this, two requests can change the same
   task, or `hold` can freeze an old budget.
2. Check the role, the owner and the current status. The wallet module checks none of these.
3. Set `freelancer_id` and the new status.
4. Call `hold`, `release` or `refund`.
5. Commit once.

## Endpoints

| Endpoint | Result |
|---|---|
| `GET /wallets/me` | own wallet |
| `GET /wallets/me/transactions` | own history, newest first, no pagination yet |
| `POST /wallets/deposit` | adds money |
| `POST /wallets/withdraw` | takes money |

The user always comes from the token, so nobody can open another user's wallet.

The router isn't connected yet. `app/main.py` has to import it and call `include_router`, the same way as for auth and
tasks.

## Known limits

- **`POST /wallets/deposit` is a mock.** Any logged in user can add money to their own wallet. Remove or protect it before real
  use.
- A repeated request is executed again. If the client resends a deposit after a timeout, it is added twice. A real
  payment provider needs an idempotency key.
- If a task row is deleted, `task_id` in its transactions becomes NULL and its frozen money can't be found by
  `_held_amount`. Refund before deleting. There is no delete endpoint now.
