from tests.conftest import accept_work, set_status, submit_work, wallet


async def _started_task(client, make_user, make_task, apply_to, budget=1000):
    owner = await make_user("client", balance=5000)
    freelancer = await make_user("freelancer")
    task_id = await make_task(owner, budget=budget)
    app_id = await apply_to(task_id, freelancer)
    r = await client.post(f"/applications/{app_id}/accept", headers=owner)
    assert r.status_code == 200, r.text
    return owner, freelancer, task_id


async def test_complete_pays_freelancer(client, make_user, make_task, apply_to):
    owner, freelancer, task_id = await _started_task(client, make_user, make_task, apply_to)

    submission_id = await submit_work(client, task_id, freelancer)
    assert (await accept_work(client, submission_id, owner)).status_code == 200

    assert await wallet(client, owner) == {"balance": 4000, "frozen": 0}
    assert await wallet(client, freelancer) == {"balance": 1000, "frozen": 0}


async def test_cancel_in_progress_refunds_client(client, make_user, make_task, apply_to):
    owner, freelancer, task_id = await _started_task(client, make_user, make_task, apply_to)

    assert (await set_status(client, task_id, "cancelled", freelancer)).status_code == 200
    assert await wallet(client, owner) == {"balance": 5000, "frozen": 0}
    assert await wallet(client, freelancer) == {"balance": 0, "frozen": 0}


async def test_wrong_transitions(client, make_user, make_task, apply_to):
    owner, freelancer, task_id = await _started_task(client, make_user, make_task, apply_to)

    # in_progress -> open isn't in the rules table
    assert (await set_status(client, task_id, "open", owner)).status_code == 409
    # owner can't cancel a task in progress (only the freelancer or an admin)
    assert (await set_status(client, task_id, "cancelled", owner)).status_code == 403
    # submit / complete / revision only go through the submissions endpoints
    for status in ("submitted", "completed", "revision_requested"):
        assert (await set_status(client, task_id, status, freelancer)).status_code == 409
    assert await wallet(client, owner) == {"balance": 4000, "frozen": 1000}
