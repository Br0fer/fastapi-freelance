from tests.conftest import accept_work, submit_work


async def _completed_task(client, make_user, make_task, apply_to):
    owner = await make_user("client", balance=5000)
    freelancer = await make_user("freelancer")
    task_id = await make_task(owner)
    app_id = await apply_to(task_id, freelancer)
    await client.post(f"/applications/{app_id}/accept", headers=owner)
    submission_id = await submit_work(client, task_id, freelancer)
    return owner, freelancer, task_id, submission_id


async def test_review_only_after_completion(client, make_user, make_task, apply_to):
    owner, freelancer, task_id, submission_id = await _completed_task(client, make_user, make_task, apply_to)
    body = {"rating": 5, "comment": "Great work"}

    # still "submitted"
    assert (await client.post(f"/tasks/{task_id}/review", json=body, headers=owner)).status_code == 409

    assert (await accept_work(client, submission_id, owner)).status_code == 200
    r = await client.post(f"/tasks/{task_id}/review", json=body, headers=owner)
    assert r.status_code == 201, r.text
    freelancer_id = r.json()["target_id"]

    # one review per task
    assert (await client.post(f"/tasks/{task_id}/review", json=body, headers=owner)).status_code == 409

    r = await client.get(f"/users/{freelancer_id}/rating", headers=freelancer)
    assert r.json() == {"user_id": freelancer_id, "reviews_count": 1, "average_rating": 5.0}
    r = await client.get(f"/users/{freelancer_id}/reviews", headers=freelancer)
    assert [rv["comment"] for rv in r.json()] == ["Great work"]


async def test_review_rules(client, make_user, make_task, apply_to):
    owner, freelancer, task_id, submission_id = await _completed_task(client, make_user, make_task, apply_to)
    await accept_work(client, submission_id, owner)

    # rating outside 1..5 is rejected by the schema
    r = await client.post(f"/tasks/{task_id}/review", json={"rating": 6}, headers=owner)
    assert r.status_code == 422
    # freelancer can't review (client-only endpoint)
    r = await client.post(f"/tasks/{task_id}/review", json={"rating": 4}, headers=freelancer)
    assert r.status_code == 403
    # another client can't review someone else's task
    stranger = await make_user("client")
    r = await client.post(f"/tasks/{task_id}/review", json={"rating": 4}, headers=stranger)
    assert r.status_code == 403


async def test_rating_of_user_without_reviews(client, make_user):
    headers = await make_user("freelancer")
    me = (await client.get("/wallets/me", headers=headers))  # just to be logged in
    assert me.status_code == 200
    r = await client.get("/users/1/rating", headers=headers)
    assert r.json() == {"user_id": 1, "reviews_count": 0, "average_rating": None}
