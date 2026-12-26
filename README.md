# News App (Django capstone)

A Django news application:
* **Journalists** write articles and newsletters, either independently or for a publisher.
* **Editors** review and approve articles.
* **Readers** subscribe to publishers and journalists and get a personal feed.

When an editor approves an article, every subscriber is **emailed** and the article is **posted to X**. A **REST API** (JSON or XML) gives third-party clients the articles from their subscriptions.

The database is **MariaDB**.

![Reader feed](docs/screenshots/03_reader_feed.png)

## Features

| Area | What it does |
|---|---|
| Accounts | Register as a reader, journalist or editor (there's a **Register** button on the login page); log in and out; reset a forgotten password by email |
| Roles and groups | Each role has a group with its permissions, created automatically by `migrate` |
| Readers | Subscribe to and unsubscribe from publishers and journalists; personal feed; browse publishers, journalists and newsletters |
| Journalists | Write articles for their publishers or independently, and edit them until approved; write newsletters, independently or for a publisher; "My work" page |
| Editors | Create publishers and assign their editors and journalists; review queue of pending articles; approve, edit and delete; manage newsletters |
| Approval | Django signals email each subscriber and post the article to X with `requests` (OAuth 1.0a), once, when the article becomes approved |
| REST API | Token, session or Basic login; JSON or XML; subscription feed, article detail, publishers, journalists, newsletters, subscribe and unsubscribe |
| Quality | 82 unit tests on MariaDB; a Postman collection (35 assertions); PEP 8 (`flake8`) and PEP 257 (`pydocstyle`) clean |

## Prerequisites

* Python 3.10 or newer
* MariaDB Server 10.5 or newer, installed and running: https://mariadb.org/download/
* Git
* Build headers for the `mysqlclient` database driver:
  * **Windows:** nothing extra; `pip` installs a ready-made wheel.
  * **macOS:** `brew install mariadb pkg-config`
  * **Ubuntu/Debian:** `sudo apt install libmariadb-dev pkg-config build-essential`

## Setup and run

### 1. Clone the repository

```bash
git clone https://github.com/cyarare12/capstone-news-app.git
```

### 2. Enter the project folder

This is the folder that contains `manage.py`.

```bash
cd capstone-news-app
```

### 3. Create and activate a virtual environment

```bash
python -m venv venv
```

| Operating system | Activate with |
|---|---|
| Windows (PowerShell) | `venv\Scripts\Activate.ps1` |
| Windows (Command Prompt) | `venv\Scripts\activate.bat` |
| macOS / Linux | `source venv/bin/activate` |

### 4. Install the dependencies

```bash
pip install -r requirements.txt
```

### 5. Create the database in MariaDB

Log in to MariaDB as root. On newer installs, `mariadb` is the same command as `mysql`.

```bash
mysql -u root -p
```

Then create the database and a user for the app, replacing `your-password` with a password of your choice:

```sql
CREATE DATABASE news_app_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'news_app_user'@'localhost' IDENTIFIED BY 'your-password';
GRANT ALL PRIVILEGES ON news_app_db.* TO 'news_app_user'@'localhost';
-- lets `python manage.py test` create and remove its own test database
GRANT ALL PRIVILEGES ON test_news_app_db.* TO 'news_app_user'@'localhost';
FLUSH PRIVILEGES;
EXIT;
```

### 6. Configure the environment

```bash
cp .env.example .env          # Windows: copy .env.example .env
```

Open `.env` and set `DB_PASSWORD` to the password from step 5. `DJANGO_SECRET_KEY` can stay empty while developing, but is required once `DJANGO_DEBUG=False`. The X settings can stay as they are; posting to X is off until you set it up.

### 7. Apply the migrations

```bash
python manage.py migrate
```

This creates all the tables in MariaDB. It also automatically creates the **Reader**, **Editor** and **Journalist** groups with their permissions.

### 8. Create an admin account (optional)

Only needed for Django's admin site at `/admin/`:

```bash
python manage.py createsuperuser
```

### 9. Start the server

```bash
python manage.py runserver
```

### 10. Open the application

Go to **http://127.0.0.1:8000/**. You'll be taken to the login page. Click **Register** to create an account.

## First use

1. **Register** a journalist, a reader and an editor, logging out after each one.
2. As the **editor**, open **Publishers** and click **Create Publisher**. Give it a name, tick the journalist and save. You're made one of its editors automatically.
3. As the **reader**, open **Publishers** and click **Subscribe**.
4. As the **journalist**, open **My work** and click **Create Article**. The publisher list shows only the publishers you've been assigned to. Submit the article.
5. As the **editor**, open the **Review queue**, click **Approve** and confirm. The message says how many subscribers were emailed and what happened on X. In the terminal running the server you'll see the email, and the post that would go to X.
6. As the **reader**, open **My feed** to see the article.

To add or remove staff later, an editor of the publisher clicks **Manage staff** on the Publishers page.

## Troubleshooting

| Problem | Fix |
|---|---|
| `Access denied for user 'news_app_user'` | Check that `DB_PASSWORD` in `.env` matches step 5, and that `DB_HOST=localhost` (the user was created for `localhost`). |
| `pip install` fails on `mysqlclient` | Install the build headers listed under Prerequisites, then run `pip install -r requirements.txt` again. |
| Pages show no styling | Keep `DJANGO_DEBUG=True` in `.env`. With `DEBUG` off, `runserver` doesn't serve CSS and JavaScript. |
| Logged-in user sees "403 Forbidden" everywhere | Run `python manage.py migrate` (it creates the groups), or `python manage.py setup_groups`. |

## Roles and permissions

| Role / group | Articles and newsletters |
|---|---|
| Reader | view |
| Editor | view, change, delete |
| Journalist | add, view, change, delete |

On top of the group permissions, `news/access.py` adds rules that the website and the API share:

| Role | Rules |
|---|---|
| Reader | Browses publishers and journalists and subscribes to them. Never sees pending articles. |
| Journalist | Writes for the publishers an editor assigned them to, or independently. Edits their own articles until they're approved, and can delete their own. Can't create or browse publishers. |
| Editor | Creates publishers and assigns their editors and journalists. Reviews, edits and deletes the content of the publishers they edit, and independent content. |

A publisher that has no editor is open to every editor, so its articles can't get stuck and any editor can take it on. The navigation bar shows each role only what it can use.

A user's group follows their role: saving the user puts them in the matching group and empties the fields that belong to other roles. These are many-to-many fields, so "no linked rows" is their equivalent of `None`. To rebuild the groups by hand, run `python manage.py setup_groups`.

## Approval: email and X

Approval is handled with **Django signals** (`news/signals.py`):

1. `pre_save` remembers whether the article was already approved, and sets the publication date when it becomes approved.
2. `post_save` detects the change from pending to approved. After the database commit it:
   * emails every reader subscribed to the article's publisher or journalist, one private email each (`news/notifications.py`)
   * posts the article to X with `requests.post` to `https://api.x.com/2/tweets`, signed with OAuth 1.0a (`news/x_client.py`)

Editing an article that's already approved never sends it again. If email or X fails, the error is logged, the editor is told and the approval stands. New newsletters are also emailed to the subscribers of their journalist and publisher, and the journalist is told how many emails were sent. Restoring a backup with `loaddata` never emails or posts anything.

Posts are shortened using X's own way of counting, where emoji, `…` and Chinese characters count as 2 and links as 23.

### Posting to X

> **Cost:** X ended its free API tier for new developers in February 2026; new accounts pay per request with prepaid credits. By default posting is off. With `X_ENABLED=True` and `X_DRY_RUN=True`, posts are printed in the terminal instead of sent.

1. In the [X Developer Console](https://developer.x.com/), create an app and give it **Read and write** permission.
2. Under *Keys and tokens*, copy the **API Key** and **Secret**. Then generate an **Access Token** and **Secret** for the account that should post.
3. Put all four values in `.env`, then set `X_ENABLED=True` and `X_DRY_RUN=False`.

### Sending real email

By default, emails are printed in the terminal. To send real ones, set `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend` in `.env`, along with `EMAIL_HOST_USER` and `EMAIL_HOST_PASSWORD`. For Gmail, use an app password.

## REST API

Get a token:

```bash
curl -X POST http://127.0.0.1:8000/api/token/ -d "username=reader_rita&password=NewsApp#2026"
```

Then send it with each request as `Authorization: Token <token>`. A request without a login gets **401**; a logged-in user who isn't allowed to do something gets **403**. Responses are JSON by default; send `Accept: application/xml` or add `?format=xml` for XML.

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/token/` | Exchange username and password for a token |
| GET | `/api/articles/` | **Approved articles from the reader's subscribed publishers and journalists** |
| POST | `/api/articles/` | Submit an article for approval (journalists only) |
| GET | `/api/articles/<id>/` | One article (pending articles are only shown to their author and to editors) |
| PUT / PATCH / DELETE | `/api/articles/<id>/` | Update or delete an article, with the same rules as the website |
| GET | `/api/newsletters/` | Newsletters from the reader's subscribed publishers and journalists |
| POST | `/api/newsletters/` | Publish a newsletter (journalists only) |
| GET | `/api/publishers/` | All publishers |
| GET | `/api/publishers/<id>/articles/` | A publisher's approved articles |
| POST / DELETE | `/api/publishers/<id>/subscribe/` | Subscribe or unsubscribe (readers only) |
| GET | `/api/journalists/` | All journalists |
| GET | `/api/journalists/<id>/articles/` | A journalist's approved articles |
| POST / DELETE | `/api/journalists/<id>/subscribe/` | Subscribe or unsubscribe (readers only) |

## Testing

### Demo data (optional)

> **For testing on your own computer only.** The demo accounts have a password that is published here, so never load them on a server other people can reach. The command refuses to run when `DJANGO_DEBUG=False`.

```bash
python manage.py seed_demo
```

This creates a publisher, some articles, two newsletters and these accounts, all with the password **`NewsApp#2026`** (choose another with `--password`):

| Username | Role | Notes |
|---|---|---|
| `editor_ella` | Editor | Editor of Tech Tribune |
| `jordan_writes` | Journalist | Writes for Tech Tribune |
| `sam_indie` | Journalist | Independent journalist |
| `reader_rita` | Reader | Follows Tech Tribune and sam_indie |
| `reader_ben` | Reader | Follows sam_indie |

### Unit tests

```bash
python manage.py test news
```

The 82 tests run on MariaDB. They cover:
* models and groups
* registration and password reset
* access control for every role
* subscriptions and the feed
* newsletters and staff of a publisher
* email and X failures, and what the editor is told
* the approval signals, with `requests.post` mocked so nothing reaches X
* the API as a third-party client: tokens, the subscription feed, XML, subscribe and unsubscribe
* sending articles and newsletters to the API as JSON or XML, and who may do so

### Postman

Import `docs/postman/News_App_API.postman_collection.json` into Postman. Run `seed_demo`, start the server, then run the collection with the **Collection Runner**. The last run passed all 35 assertions across 24 requests; the output is in `docs/postman/newman_run.txt`.

![Postman run](docs/postman/postman_run.png)

### Code style

```bash
pip install flake8 pydocstyle
flake8 .        # PEP 8
pydocstyle .    # PEP 257 docstrings
```

## Project structure

```
capstone-news-app/
├── manage.py
├── requirements.txt
├── .env.example                # copy to .env
├── design.md                   # requirements, database and UI design
├── docs/                       # screenshots and the Postman collection
├── news_app/                   # settings (MariaDB, email, REST framework, X) and URLs
└── news/
    ├── models.py               # CustomUser (role), Publisher, Article, Newsletter
    ├── groups.py               # role groups, created after migrate
    ├── access.py               # ownership rules shared by the website and the API
    ├── feeds.py                # subscription queries shared by the website and the API
    ├── signals.py              # approval -> email + X
    ├── notifications.py        # subscriber emails
    ├── x_client.py             # requests + OAuth 1.0a post to X
    ├── views.py / forms.py / urls.py / admin.py
    ├── api_views.py / serializers.py
    ├── management/commands/    # setup_groups, seed_demo
    ├── templates/news/         # pages (Bootstrap layout in base.html)
    ├── static/news/bootstrap/  # local copy of Bootstrap
    └── tests.py
```

## Screenshots

| | |
|---|---|
| ![Login](docs/screenshots/01_login.png) **Login with Register button** | ![Register](docs/screenshots/02_register.png) **Registration** |
| ![Publishers](docs/screenshots/04_publishers_subscribe.png) **Subscribe to publishers** | ![My work](docs/screenshots/05_journalist_my_work.png) **Journalist: my work** |
| ![Review queue](docs/screenshots/06_editor_review_queue.png) **Editor: review queue** | ![Approved](docs/screenshots/08_editor_approved.png) **Editor: after approving** |
| ![Approve](docs/screenshots/07_editor_approve.png) **Editor: approve an article** | ![Create publisher](docs/screenshots/09_create_publisher.png) **Editor: create a publisher and assign staff** |

## Design

See [`design.md`](design.md) for the requirements, the database design, the approval flow and the UI plan.
