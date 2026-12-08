from tests.conftest import accept_work, submit_work, wallet


async def _started_task(client, make_user, make_task, apply_to):
    owner = await make_user("client", balance=5000)
    freelancer = await make_user("freelancer")
    task_id = await make_task(owner, budget=1000)
    app_id = await apply_to(task_id, freelancer)
    r = await client.post(f"/applications/{app_id}/accept", headers=owner)
    assert r.status_code == 200, r.text
    return owner, freelancer, task_id


async def _task_status(client, task_id, headers):
    return (await client.get(f"/tasks/{task_id}", headers=headers)).json()["status"]


async def test_revision_loop_then_accept(client, make_user, make_task, apply_to):
    owner, freelancer, task_id = await _started_task(client, make_user, make_task, apply_to)

    first = await submit_work(client, task_id, freelancer)
    assert await _task_status(client, task_id, owner) == "submitted"

    # can't submit again while the first one waits for review
    r = await client.post(
        f"/tasks/{task_id}/submissions",
        json={"content": "Another version here."},
        headers=freelancer,
    )
    assert r.status_code == 409

    r = await client.post(
        f"/submissions/{first}/request-revision",
        json={"feedback": "The contact form doesn't send."},
        headers=owner,
    )
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "revision_requested"
    assert r.json()["reviewed_at"] is not None
    assert await _task_status(client, task_id, owner) == "revision_requested"
    # no money moved yet
    assert await wallet(client, owner) == {"balance": 4000, "frozen": 1000}

    second = await submit_work(client, task_id, freelancer)
    r = await accept_work(client, second, owner)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "accepted"
    assert await _task_status(client, task_id, owner) == "completed"
    assert await wallet(client, owner) == {"balance": 4000, "frozen": 0}
    assert await wallet(client, freelancer) == {"balance": 1000, "frozen": 0}

    subs = (await client.get(f"/tasks/{task_id}/submissions", headers=freelancer)).json()
    assert [(s["id"], s["status"]) for s in subs] == [
        (second, "accepted"),
        (first, "revision_requested"),
    ]


async def test_reviewed_submission_cannot_be_reviewed_again(
    client, make_user, make_task, apply_to
):
    owner, freelancer, task_id = await _started_task(client, make_user, make_task, apply_to)
    sub = await submit_work(client, task_id, freelancer)

    assert (await accept_work(client, sub, owner)).status_code == 200
    # a second accept must not pay twice
    assert (await accept_work(client, sub, owner)).status_code == 409
    r = await client.post(
        f"/submissions/{sub}/request-revision",
        json={"feedback": "Changed my mind."},
        headers=owner,
    )
    assert r.status_code == 409
    assert await wallet(client, freelancer) == {"balance": 1000, "frozen": 0}


async def test_submission_permissions(client, make_user, make_task, apply_to):
    owner, freelancer, task_id = await _started_task(client, make_user, make_task, apply_to)
    other_freelancer = await make_user("freelancer")
    other_client = await make_user("client")

    body = {"content": "I did it instead, pay me."}
    r = await client.post(f"/tasks/{task_id}/submissions", json=body, headers=other_freelancer)
    assert r.status_code == 403

    sub = await submit_work(client, task_id, freelancer)
    assert (await accept_work(client, sub, other_client)).status_code == 403
    assert (await client.get(f"/tasks/{task_id}/submissions", headers=other_freelancer)).status_code == 403
    # revision needs feedback
    r = await client.post(f"/submissions/{sub}/request-revision", json={}, headers=owner)
    assert r.status_code == 422


async def test_cannot_submit_to_open_task(client, make_user, make_task, apply_to):
    owner = await make_user("client", balance=5000)
    freelancer = await make_user("freelancer")
    task_id = await make_task(owner)
    r = await client.post(
        f"/tasks/{task_id}/submissions",
        json={"content": "Submitting before being hired."},
        headers=freelancer,
    )
    assert r.status_code == 403
