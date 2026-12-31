# Put StudyPilot online for free

This guide uses **Streamlit Community Cloud**, which is free for public apps. It takes about 20 minutes. You need a [GitHub](https://github.com) account and, if you want AI answers for visitors, a free [Groq key](https://console.groq.com/keys).

## Before you start: four checks

Do these before the code becomes public. Once it is public, others can copy it, and taking it back is no longer possible.

**1. No secrets in Git, now or in any old commit.** This command must print nothing:

```powershell
git log --all --oneline -- .env .streamlit/secrets.toml
```

**2. Your name and email address.** Every commit contains both, and a public repository shows them to everyone. See what yours say:

```powershell
git log --format="%an <%ae>" | Sort-Object -Unique
```

GitHub can give you a private address to use in place of your real one:

1. On GitHub, click your profile picture, then **Settings > Emails**. Tick **Keep my email addresses private**.
2. Copy the address shown there. It looks like `12345678+YOUR-USERNAME@users.noreply.github.com`.
3. Use it for new commits:

```powershell
git config user.name "YOUR-PUBLIC-NAME"
```
```powershell
git config user.email "12345678+YOUR-USERNAME@users.noreply.github.com"
```

4. Replace it in the commits you already have. Change the name and address in this command first. It rewrites the history, so do it only **before** the first push, with no unsaved changes. The dates stay the same:

```powershell
git filter-branch -f --env-filter "export GIT_AUTHOR_NAME='YOUR-PUBLIC-NAME' GIT_COMMITTER_NAME='YOUR-PUBLIC-NAME' GIT_AUTHOR_EMAIL='12345678+YOUR-USERNAME@users.noreply.github.com' GIT_COMMITTER_EMAIL='12345678+YOUR-USERNAME@users.noreply.github.com'" -- --all
```

Run the check from the start of this step again. It must show one line, with the new name and address.

**3. The tests pass.**

```powershell
.venv\Scripts\python -m pip install -r requirements-dev.txt
```
```powershell
.venv\Scripts\python -m pytest
```

**4. The licence.** `LICENSE` names the author of StudyPilot. The MIT licence lets you use and change the code, but that line must stay.

## Step 1: Put the code on GitHub

1. Go to [github.com/new](https://github.com/new).
2. Name the repository `studypilot` and choose **Public**.
3. Leave the README, .gitignore and licence options off, because the project has its own files.
4. Click **Create repository**.
5. Run these commands in the project folder, with your own username:

```powershell
git remote add origin https://github.com/YOUR-USERNAME/studypilot.git
```
```powershell
git push -u origin main
```

Git may open a browser window and ask you to sign in.

6. Open the **Actions** tab of your repository. The tests start by themselves after every push, and a green tick means they passed. The first run takes a few minutes.

## Step 2: Create the app

1. Go to [share.streamlit.io](https://share.streamlit.io) and sign in with GitHub.
2. Click **Create app** at the top right, then **Deploy now** under **Deploy a public app from GitHub**.
3. Fill in:
   - **Repository:** `YOUR-USERNAME/studypilot`
   - **Branch:** `main`
   - **Main file path:** `app.py`
   - **App URL:** choose a short name, such as `studypilot-yourname`
4. Click **Advanced settings**.
5. Under **Python version**, choose **3.12**.
6. Paste this into **Secrets**:

```toml
GROQ_API_KEY = "paste-your-key-here"
STUDYPILOT_MULTIUSER = "1"
```

7. Click **Save**, then **Deploy**.

The first start takes a few minutes, because it installs everything. The first upload also downloads the search model, once per start.

### Should I add my own key?

| Choice | Result |
|---|---|
| **Without a key** (start here) | Remove the `GROQ_API_KEY` line. The demo shows all six features, because it does not need a key. Visitors who want AI answers about their own lecture paste their own free key in the sidebar. |
| **With your key** | Visitors can also use AI on their own lectures at once. StudyPilot allows 40 AI requests an hour per visitor and 200 for everyone together, but the free Groq key I tested allowed only 100 a day. A few busy visitors can use up your day. |

Start without a key. Nobody can then use up your limit, and there is no secret to leak. You can add one later under **Settings > Secrets**. A free Groq account without a payment card cannot cost you money, and you can delete a key at any time in the Groq console.

**Do not remove `STUDYPILOT_MULTIUSER`.** Without it, every visitor shares the same files and scores.

## Step 3: Check that it works

Open your app link and go through this list:

- [ ] The page address contains `?space=` and a long code, and a notice explains privacy.
- [ ] **Try the demo** opens within a few seconds, and **Next** leads through all six pages.
- [ ] Your link with `?demo=1` at the end opens the demo directly.
- [ ] The sample exam can be submitted, and the result downloads as a PDF.
- [ ] **Leave the demo** brings back the upload page, and a small PDF can be uploaded.
- [ ] If you added a key: the sidebar says **Groq connected**, and "What is overfitting?" gives an answer with a yellow page badge.
- [ ] The dark mode switch works, and flashcards react to the Space key.
- [ ] A second browser, or a private window, shows an empty library.

Then put the link in three places: at the top of `README.md` (there is a comment that shows where), in your GitHub repository's **About** box, and on your CV. Share the version that ends in `?demo=1`, but never one that contains `?space=`.

## Good to know

**Data is temporary.** Streamlit does not promise to keep files that an app saves. A restart or a new version can delete uploads and scores. StudyPilot also deletes any space that nobody has opened for 7 days. For a demo that is fine. To keep data, move it to a hosted database.

**Uploads are smaller on a public site.** Each visitor can keep 10 files of up to 300 pages and 120,000 words. You can change these numbers in `studypilot/config.py`, under `PUBLIC_LIMITS`.

**The private code is not a password.** Anyone with the full address, including `?space=...`, can open that space. Share the short address without it, and ask visitors not to upload private files.

**The app sleeps.** After 12 hours without visitors it goes to sleep. The next visitor clicks a button to wake it. Open it yourself before an interview.

**Updates are automatic.** Every `git push` to `main` updates the app.

## If something goes wrong

Open your app and click **Manage app** at the bottom right to see the log.

| Problem | Fix |
|---|---|
| The install fails | Check that Python 3.12 was chosen. To change it, delete the app and create it again. |
| "No API key found" | Open the app's **Settings > Secrets**. The name must be exactly `GROQ_API_KEY`, with the key in quotes. |
| "You have reached the free limit" | Wait a minute. If the message says that *today's* allowance is used up, try again later in the day or paste another provider's key in the sidebar. |
| "No model called ..." | Free models change over time. Pick a current one from [Groq's list](https://console.groq.com/docs/models) and add `LLM_MODEL = "its-name"` to the secrets. |
| The app stops with a memory error | Restart it from **Manage app**. Upload smaller files. |
