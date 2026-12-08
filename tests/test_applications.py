from tests.conftest import set_status, wallet


async def test_accept_holds_money_and_starts_task(
    client, make_user, make_task, apply_to
):
    owner = await make_user("client", balance=5000)
    f1 = await make_user("freelancer")
    f2 = await make_user("freelancer")
    task_id = await make_task(owner, budget=1200)
    app1 = await apply_to(task_id, f1)
    app2 = await apply_to(task_id, f2)

    r = await client.post(f"/applications/{app1}/accept", headers=owner)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "accepted"

    task = (await client.get(f"/tasks/{task_id}", headers=owner)).json()
    assert task["status"] == "in_progress"
    assert await wallet(client, owner) == {"balance": 3800, "frozen": 1200}

    apps = (await client.get(f"/tasks/{task_id}/applications", headers=owner)).json()
    statuses = {a["id"]: a["status"] for a in apps}
    assert statuses == {app1: "accepted", app2: "rejected"}


async def test_accept_without_money_changes_nothing(
    client, make_user, make_task, apply_to
):
    owner = await make_user("client", balance=100)
    freelancer = await make_user("freelancer")
    task_id = await make_task(owner, budget=1000)
    app_id = await apply_to(task_id, freelancer)

    r = await client.post(f"/applications/{app_id}/accept", headers=owner)
    assert r.status_code == 402

    task = (await client.get(f"/tasks/{task_id}", headers=owner)).json()
    assert task["status"] == "open"
    assert await wallet(client, owner) == {"balance": 100, "frozen": 0}
    apps = (await client.get(f"/tasks/{task_id}/applications", headers=owner)).json()
    assert apps[0]["status"] == "pending"


async def test_second_accept_on_same_task_fails(
    client, make_user, make_task, apply_to
):
    owner = await make_user("client", balance=5000)
    f1 = await make_user("freelancer")
    f2 = await make_user("freelancer")
    task_id = await make_task(owner, budget=1000)
    app1 = await apply_to(task_id, f1)
    app2 = await apply_to(task_id, f2)

    assert (await client.post(f"/applications/{app1}/accept", headers=owner)).status_code == 200
    # app2 got auto-rejected, so it is no longer pending
    assert (await client.post(f"/applications/{app2}/accept", headers=owner)).status_code == 409
    assert await wallet(client, owner) == {"balance": 4000, "frozen": 1000}


async def test_duplicate_apply_and_reapply_after_withdraw(
    client, make_user, make_task, apply_to
):
    owner = await make_user("client")
    freelancer = await make_user("freelancer")
    task_id = await make_task(owner)
    app_id = await apply_to(task_id, freelancer)

    body = {"message": "Applying a second time, please."}
    r = await client.post(f"/tasks/{task_id}/applications", json=body, headers=freelancer)
    assert r.status_code == 409

    r = await client.post(f"/applications/{app_id}/withdraw", headers=freelancer)
    assert r.json()["status"] == "withdrawn"

    r = await client.post(f"/tasks/{task_id}/applications", json=body, headers=freelancer)
    assert r.status_code == 201
    assert r.json()["id"] == app_id
    assert r.json()["status"] == "pending"


async def test_permissions(client, make_user, make_task, apply_to):
    owner = await make_user("client", balance=5000)
    other_client = await make_user("client", balance=5000)
    freelancer = await make_user("freelancer")
    task_id = await make_task(owner)
    app_id = await apply_to(task_id, freelancer)

    assert (await client.post(f"/applications/{app_id}/accept", headers=other_client)).status_code == 403
    assert (await client.post(f"/applications/{app_id}/reject", headers=other_client)).status_code == 403
    assert (await client.get(f"/tasks/{task_id}/applications", headers=freelancer)).status_code == 403
    # clients can't apply at all (role check in the dependency)
    r = await client.post(
        f"/tasks/{task_id}/applications",
        json={"message": "I am a client, but let me in."},
        headers=other_client,
    )
    assert r.status_code == 403


async def test_cannot_apply_to_cancelled_task(client, make_user, make_task):
    owner = await make_user("client")
    freelancer = await make_user("freelancer")
    task_id = await make_task(owner)
    assert (await set_status(client, task_id, "cancelled", owner)).status_code == 200

    r = await client.post(
        f"/tasks/{task_id}/applications",
        json={"message": "Is this still available?"},
        headers=freelancer,
    )
    assert r.status_code == 409
