# EduDesk by Rexmount Holdings

School fees management for primary schools in Lesotho, with results and report cards coming next.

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

Open http://127.0.0.1:8000 and log in as `admin` or `bursar` (password `demo12345`).

**Never run `seed_demo` on a real school's database.** For a real school, run `python manage.py setup_roles` and
`python manage.py createsuperuser` instead.

## Setting up a real school

1. Log in as the superuser, open **Setup** (the Django admin).
2. **School profile:** school name, address, phone (shown on receipts).
3. **Academic year** with its **terms**; tick *is current* on the current year and term.
4. **Grades** (Grade 1 to Grade 7) and **classes** (e.g. Grade 1A, Grade 1B). Importing learners also creates these.
5. **Fee items** for each grade and term.
6. **Learners → Import from Excel** (download the template from that page).
7. **Users:** add the bursar and put them in the *Bursar* group.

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

Then run `python manage.py collectstatic`, and serve over **HTTPS**, because the system holds learners' and
parents' personal details. Back up the database every day.

## Tests

```bash
python manage.py test
```

## Roadmap

- [x] Fees: learners, fee setup, payments, receipts, statements, arrears
- [ ] SMS balance reminders to guardians
- [ ] Marks entry, class positions and PDF report cards
- [ ] Parent portal / USSD
- [ ] Online payment via M-Pesa and EcoCash APIs
