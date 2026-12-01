FROM, TO, WHO, WHAT
open, in_progress, owner, owner verifies all applications on the task and picks a person to for that task
open, cancelled, owner/admin, tasks disappears from the all freelancers list
open, completed, -, 409
open, submitted, -, 409
open, revision_requested, -, 409
open, disputed, -, 409
in_progress, open, -, 409
in_progress, completed, -, 409
in_progress, cancelled, working_freelancer/admin, cancels the job he took
in_progress, submitted, working_freelancer, task goes to review for the owner
in_progress, revision_requested, -, 409
in_progress, disputed, owner, task stops until resolved with both parties via talking, then cancelled or kept in_progress
completed, anything, -, 409
cancelled, open, owner, visible to all freelancers
cancelled, others, -, 409
submitted, revision_requested, owner, task goes back to working_freelancer
submitted, completed, owner, task is kept in the working_freelancer's profile as completed and he gets his funds. Only owner can change it cause he is reviewing it. # MONEY IS INCLUDED
submitted, other, -, 409
revision_requested, submitted, working_freelancer, he remade the job as requested and sent for review(open question)
revision_requested, other, -, 409
disputed, in_progress, admin, just goes back to normal
disputed, cancelled, admin, cancel the job, keep the freelancer_id till job is opened again

working freelancer = freelancer is tied to the job he works on
owner = task's client_id is the owner
admin = role "admin"

if transition isnt listed, helper declines it.

# Who can see tasks by id?

Owner can see his tasks by id
Freelancer can see the tasks he took by id
**Admin can see all the tasks**

# TaskReadPublic

Can be seen by all freelancers, clients can only see their own tasks(login is required)
Only tasks with status OPEN will be seen in TaskReadPublic

# Errors Handling

404 for tasks that dont exist
403 for tasks that arent allowed for current user
