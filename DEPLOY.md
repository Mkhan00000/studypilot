# Put StudyPilot online for free

This guide uses **Streamlit Community Cloud**, which is free for public apps. It takes about 20 minutes. You need a [GitHub](https://github.com) account and a free [Groq key](https://console.groq.com/keys).

## Before you start: four checks

Do these before the code becomes public.

**1. No secrets in Git.** This command must print nothing:

```powershell
git ls-files .env .streamlit/secrets.toml
```

**2. Your email address.** Every commit contains the author's email, and a public repository shows it to everyone. See what your commits use:

```powershell
git log -1 --format="%an <%ae>"
```

If you want to keep it private, use the private address GitHub gives you:

1. On GitHub, open **Settings > Emails** and tick **Keep my email addresses private**. Copy the address that ends in `@users.noreply.github.com`.
2. Set it for this project:

```powershell
git config user.email "YOUR-ADDRESS@users.noreply.github.com"
```

3. Replace it in the commits you already have. This rewrites the history, so do it only **before** the first push:

```powershell
git rebase --root --exec "git commit --amend --no-edit --reset-author"
```

This also gives every commit the current date.

**3. The tests pass.**

```powershell
python -m pytest
```

**4. Your name in the licence.** Open `LICENSE` and replace "The StudyPilot author" with your own name, or a name you are happy to show in public.

## Step 1: Put the code on GitHub

1. Go to [github.com/new](https://github.com/new).
2. Name the repository `studypilot` and choose **Public**.
3. Leave the README, .gitignore and licence options off, because the project has its own files.
4. Click **Create repository**.
5. Run these commands in the project folder, with your own username:

```powershell
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/studypilot.git
git push -u origin main
```

Git may open a browser window and ask you to sign in.

6. Open the **Actions** tab of your repository. The tests start by themselves after every push, and a green tick means they passed. The first run takes a few minutes.

## Step 2: Create the app

1. Go to [share.streamlit.io](https://share.streamlit.io) and sign in with GitHub.
2. Click **Create app**, then choose the option for an app you already have.
3. Fill in:
   - **Repository:** `YOUR-USERNAME/studypilot`
   - **Branch:** `main`
   - **Main file path:** `app.py`
   - **App URL:** choose a short name, such as `studypilot-yourname`
4. Click **Advanced settings**.
5. Choose **Python 3.12**.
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
| **With your key** | Visitors can use every feature at once. StudyPilot allows 40 AI requests an hour per visitor and 200 for everyone together. The free Groq key I tested allowed only 100 a day, so a few busy visitors can use it up. They can then paste their own key. |
| **Without a key** | Remove the `GROQ_API_KEY` line. Visitors can use the samples, or paste their own key in the sidebar. |

For a portfolio, using your key gives the best first impression. Groq's free plan has no card attached, so it cannot cost you money. You can delete the key at any time in the Groq console.

**Do not remove `STUDYPILOT_MULTIUSER`.** Without it, every visitor shares the same files and scores.

## Step 3: Check that it works

Open your app link and go through this list:

- [ ] The page address contains `?space=` and a long code, and a notice explains privacy.
- [ ] The sidebar says **Groq connected**.
- [ ] **Open sample** loads *Machine Learning Foundations*.
- [ ] A question such as "What is overfitting?" gives an answer with a yellow page badge.
- [ ] A question such as "Who won the World Cup?" gets an honest "I could not find this".
- [ ] A 2-question mock exam can be created and submitted, and the result downloads as a PDF.
- [ ] The dark mode switch works, and flashcards react to the Space key.
- [ ] A second browser, or a private window, shows an empty library.

Then add the link to the top of `README.md`, to your GitHub repository's **About** box and to your CV.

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
