# EduDesk by Rexmount Holdings

School management for primary schools in Lesotho: fees, teaching and parent notifications, with a library and inventory coming next.

*Every service. One standard.*

## What it does (version 1: fees)

- **Learners and classes:** add learners one by one or **import your existing Excel/CSV class lists**
- **Fee setup per grade and term:** e.g. Tuition M1,100 + School fund M150
- **Record payments:** cash, M-Pesa, EcoCash or bank, with a required reference for mobile money and bank payments
- **Printable receipts:** numbered automatically (`RCP-2027-00001`)
- **Learner statements:** charged, paid and balance per term, with credits shown when parents overpay
- **Dashboard:** expected vs collected this term, collection rate, payments by method
- **Arrears report:** who owes what, per class, with guardian phone numbers. Print it or download as CSV.
- **Roles:** *Bursar* records payments; *School admin* also manages learners and fees. Every payment records who captured it.

## Version 1.1: teaching and parent notifications

- **Teacher role:** teachers see only the classes and subjects they are assigned, plus how many learners each class has
- **Tests and marks:** create a test ("out of 50"), type marks for the whole class on one screen, with absent learners left blank
- **Performance:** each learner's average per subject and overall for the term, class positions, and averages below 50% shown in red
- **Assignments:** when a teacher gives an assignment, every parent with an email on file gets a message with the task and due date, so they can remind their child
- **Background email worker:** pages only *queue* emails; a separate worker sends them. If the email server is down, nothing else in EduDesk stops working, and emails go out when it's back (each one is retried up to 5 times)

## How the system is organised

EduDesk is a **modular monolith**: one application split into separate modules (Django apps), each owning its own data.

| Module | Folder | Role that uses it |
|---|---|---|
| School records | `school/` | School admin |
| Fees | `fees/` | Bursar |
| Teaching | `academics/` | Teacher |
| Notifications | `notifications/` | Runs in the background |
| Library *(planned)* | | Librarian |
| Inventory *(planned)* | | Storekeeper |

Modules talk to each other through small service functions, not each other's internals, so any module can later become its own service if it needs to scale on its own.

## Run it on your computer

You need Python 3.10 or newer.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo         # demo school, 85 learners (optional)
python manage.py runserver
```

Open http://127.0.0.1:8000 and log in as `admin`, `bursar` or `teacher` (password `demo12345`).

To send queued emails, open a second terminal (with the venv active) and run:

```bash
python manage.py send_notifications --loop
```

On your computer, emails are printed in that terminal instead of being sent. The demo parents use `example.com` addresses, so nothing reaches a real inbox.

**Never run `seed_demo` on a real school's database.** For a real school, run `python manage.py setup_roles` and
`python manage.py createsuperuser` instead.

## Setting up a real school

1. Log in as the superuser, open **Setup** (the Django admin).
2. **School profile:** school name, address, phone (shown on receipts).
3. **Academic year** with its **terms**; tick *is current* on the current year and term.
4. **Grades** (Grade 1 to Grade 7) and **classes** (e.g. Grade 1A, Grade 1B). Importing learners also creates these.
5. **Fee items** for each grade and term.
6. **Learners → Import from Excel** (download the template from that page).
7. **Subjects** and **Teaching assignments** (which teacher teaches which subject to which class).
8. **Users:** put the bursar in the *Bursar* group and each teacher in the *Teacher* group.
9. **Learners:** add each parent's email so they receive assignment notices.

## How balances work

A learner is charged the fee items of their **current grade** for every term that has started (plus the current term).
Payments are recorded against a term. Balance = charged - paid; a negative balance is a credit.

## Settings for going live

Set these environment variables on the server:

| Variable | Example |
|---|---|
| `DJANGO_SECRET_KEY` | a long random string |
| `DJANGO_DEBUG` | `0` |
| `DJANGO_ALLOWED_HOSTS` | `edudesk.example.co.ls` |
| `DJANGO_EMAIL_HOST`, `DJANGO_EMAIL_PORT`, `DJANGO_EMAIL_USER`, `DJANGO_EMAIL_PASSWORD` | your email provider's SMTP details |
| `DJANGO_FROM_EMAIL` | `EduDesk <noreply@yourschool.co.ls>` |

Run `python manage.py send_notifications --loop` as its own background service (for example with systemd) next to the web server.

Then run `python manage.py collectstatic`, and serve over **HTTPS**, because the system holds learners' and
parents' personal details. Back up the database every day.

## Tests

```bash
python manage.py test
```

## Roadmap

- [x] Fees: learners, fee setup, payments, receipts, statements, arrears
- [x] Teaching: teacher role, tests and marks, performance, class positions
- [x] Assignments with email notices to parents (background worker)
- [ ] Library: book catalogue, loans per learner, overdue and lost-book report at year end
- [ ] Inventory: stock in and out, items issued to staff and classes
- [ ] PDF report cards
- [ ] SMS / WhatsApp notices to parents
- [ ] Parent portal / USSD
- [ ] Online payment via M-Pesa and EcoCash APIs
