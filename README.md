# Cart Recovery Agent

An AI agent that reviews abandoned carts from the Google Merchandise Store public data and works out its own recovery strategy for each one, including leaving it alone. It decides independently within the seven core business policies in `prompts/policies.md`: prioritization, communication limits, segmentation, purchase intent, cost limits, explainability and human oversight. The policies are mandatory limits enforced in code; they do not dictate the recommendation. Anything beyond them becomes a proposal for management. It runs on this historical data as a simulation and can also recommend store-wide ways to reduce abandonment.

The agent only **recommends**. No email is sent and no customer is contacted.

## Access this project and its data

The project and both datasets are on GitHub at [github.com/jkiongozi/cart-recovery-project](https://github.com/jkiongozi/cart-recovery-project). The repository is public, so anyone can view it.

### Just look at the data, without installing anything

1. Open [github.com/jkiongozi/cart-recovery-project](https://github.com/jkiongozi/cart-recovery-project).
2. Click one of the two Excel files:
   - `Google_Merchandise_US_Cart_Sessions_2016_17 (1).xlsx`: Aug 2016 to Aug 2017
   - `Google Merchandise Store GA4 E-commerce Dataset (1).xlsx`: Nov 2020 to Jan 2021
3. Click **Download raw file** (the download icon at the top right of the file) and open it in Excel. The first sheet explains the data and the second sheet holds it.
4. The `data` folder has the cleaned results, for example `data/open_carts.csv` (the open carts the agent reviews) and `data/data_quality_report.md`. Click a file to view it.

### Download the project and work on it

You need [Python 3.13](https://www.python.org/downloads/), [Git](https://git-scm.com/downloads) and [VS Code](https://code.visualstudio.com/). The AI agent also needs your own OpenAI API key; the data viewer and dashboard do not.

1. Open VS Code, then **Terminal**, then **New Terminal**.
2. Go to the folder where you want the project, for example your Documents folder:

```powershell
cd $HOME\Documents
```

3. Download the project:

```powershell
git clone https://github.com/jkiongozi/cart-recovery-project.git
cd cart-recovery-project
code .
```

   The last line opens the project in VS Code. Use the terminal in that window from now on.

4. Create a virtual environment and install the packages:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

   If PowerShell blocks the activate script, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned` and try again. You should see `(.venv)` at the start of the line.

5. Prepare the data (the Excel files are already in the folder):

```powershell
python prepare_data.py
```

6. Browse both datasets in your browser:

```powershell
streamlit run data_viewer.py
```

   Switch between the two files in the left sidebar, filter them, and download rows as CSV. Press Ctrl+C in the terminal to stop.

7. To use the AI agent, add your own OpenAI key (see **Start here** below, step 2), then run `python agent.py`.

Each time you come back, open the folder in VS Code and run `.\.venv\Scripts\Activate.ps1` before the other commands.

### Make changes and share them

To save changes to GitHub you must be added as a collaborator. Without that, you can still change your own copy.

**Owner (Janeth): add a collaborator**

1. On the repository page, click **Settings**, then **Collaborators**, then **Add people**.
2. Enter their GitHub username or email and click **Add**.
3. They accept the invitation from their email or from github.com/notifications.

**Collaborator: get the latest version, then save your changes**

```powershell
git pull
```

Run this before you start, so you have everyone's latest changes. When you are done:

```powershell
git add .
git commit -m "Describe what you changed"
git push
```

The first push may open a browser window to sign in to GitHub. If `git push` is refused because someone else pushed first, run `git pull` and then `git push` again.

Never commit a `.env` file: it holds a private API key. `.gitignore` already keeps it out.

## Start here

You need Python 3.13, an OpenAI API key with **All** permissions and credit on the account, and the two dataset files (see **How to get the datasets** below).

**1. Create a virtual environment and install the packages** (in the VS Code terminal, in the project folder)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If PowerShell blocks the activate script, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned` and try again.

**2. Add your OpenAI key**

```powershell
Copy-Item .env.example .env
```

Open `.env` and replace `sk-your-key` with your own key, with no spaces or quotes. Never share or commit this file; `.gitignore` keeps it off GitHub.

**3. Prepare the data and start the agent**

```powershell
python prepare_data.py
python agent.py
```

At `You:`, try:

- `Review my 5 most recent carts`
- `Review my 5 highest-value carts`
- `Summarize all my carts`
- `How does 2016-17 compare with 2020-21?`
- `How can I reduce cart abandonment?`

Type `quit` to stop. Each review is saved to `data/latest_review.md`.

**The full app (recommended):** run `streamlit run agent_app.py` (or double-click `run_agent_app.bat`). It has four tabs:

- **Ask the agent:** chat with example questions in the sidebar. Under each reply: charts of the agent's risk vs. purchase intent and its suggested actions, the full review table, and the data each tool returned.
- **Cart insights:** carts by purchase intent, how often similar carts came back on their own, cart sizes with the high-value cut-off, which incentive the 20% cap allows, and a filterable cart table.
- **Budget planner:** move the budget slider to see which carts the policy 5 budget demonstration would give an incentive in a second message, and what it costs.
- **Policies:** the communication window (after 24 hours, up to 2 messages within 7 days) and the full policy text.

The charts work without an OpenAI key; only the chat needs one.

**Or ask in your browser:** run `streamlit run ask_agent.py` (or double-click `run_ask_agent.bat`). Click an example question in the sidebar or type your own. Each answer shows the data the agent used underneath it: the carts, the summary tables, the 2016-17 vs. 2020-21 comparison, or abandonment by group, with charts. Click **Start a new conversation** to clear it.

| Command | What it does |
| --- | --- |
| `python prepare_data.py` | Rebuilds the clean data from the Excel files. Run it again after any change to this file or the Excel files |
| `python agent.py` | Starts the chat agent |
| `python agent2.py` | Starts the same agent with no policies, to compare how the AI behaves without rules |
| `streamlit run ask_agent2.py` | Agent 2 in your browser: chat, charts of its results, and a side-by-side comparison with `agent.py` |
| `streamlit run dashboard.py` | Opens the dashboard |
| `streamlit run agent_app.py` | The full app: chat with the agent plus cart, budget and policy charts |
| `streamlit run ask_agent.py` | Ask the agent in your browser, with one-click example questions, and see the tables and charts behind each answer |
| `streamlit run data_viewer.py` | Opens a page for browsing both datasets: filters, charts and the full table |
| `python risk.py` | Saves the rules baseline to `data/cart_recommendations.csv` |
| `python test_agent.py` | Runs the offline checks. Needs no API call. Never writes into `data/` |
| `python test_scenarios.py` | Tests policy enforcement on 37,488 scenario checks (every customer type, cart value, checkout stage, consent setting and day, with 12 good and bad strategy plans and 6 human-review requests) plus 200 real carts. Saves `data/scenario_results.csv`. Add `--live` to let the real AI review scenario carts too (needs the API key) |
| `python export_recommendations.py` | Re-checks `data/recommendations_export.csv` against the current policies (or rebuilds it from the decision log): the latest decision per cart. Add `--all` for every decision |
| `python scenario_report.py` | Groups all open carts into 18 customer and cart scenarios and tests 7 strategies on every cart. Saves `data/scenario_report.csv` |
| `streamlit run compare_app.py` | **Agent comparison app:** ask both agents the same question, run both on the same carts, and compare everything they have saved. See **Compare the two agents in your browser** below |
| `streamlit run scenario_app.py` | **Scenario testing app:** scenario charts, try your own strategy on any cart, and run the tests with a button |
| `run_tests.bat`, `run_live_test.bat`, `run_export.bat`, `run_compare_app.bat`, `run_scenario_app.bat` | Double-click shortcuts for the commands above (they activate `.venv` first) |

## How to get the datasets

The project needs two files in the project folder. Both are included in the GitHub repository; Option B explains how to rebuild them from Google's original data.

| File | Period | Source in BigQuery |
| --- | --- | --- |
| A name containing `2016_17`, for example `Google_Merchandise_US_Cart_Sessions_2016_17.xlsx` | Aug 2016 to Aug 2017 | `bigquery-public-data.google_analytics_sample` |
| A name containing `GA4`, for example `Google Merchandise Store GA4 E-commerce Dataset.xlsx` | Nov 2020 to Jan 2021 | `bigquery-public-data.ga4_obfuscated_sample_ecommerce` |

Both are free public datasets from Google: anonymized Google Analytics data from the Google Merchandise Store, filtered to the United States and to sessions where something was added to the cart.

### Option A: use the Excel files in the GitHub repository

Both Excel files are already in the repository, so if you downloaded the project with `git clone` you have them. Skip to step 10 below.

### Option B: download them yourself from Google BigQuery

You need a Google account. The BigQuery sandbox is free and needs no credit card.

1. Go to [console.cloud.google.com/bigquery](https://console.cloud.google.com/bigquery) and sign in with your Google account.
2. If asked, accept the terms and create a project (any name, for example `cart-recovery`). The free sandbox is enough.
3. Click the **+** tab (or **Compose new query**) to open a query editor.
4. In this project, open `sql/ua_2016_17.sql`, copy everything in it, and paste it into the editor.
5. Click **Run**. It takes up to a minute and returns about 33,700 rows.
6. Click **Save results** (or **Export**), then **CSV (local file)**.
7. Rename the downloaded file to `Google_Merchandise_US_Cart_Sessions_2016_17.csv`.
8. Repeat steps 3 to 7 with `sql/ga4_2020_21.sql`. It returns about 6,700 rows. Rename that file to `Google_Merchandise_GA4_2020_21.csv`.
9. Put both files in the project folder, next to `agent.py`. Excel (`.xlsx`) or CSV both work, as long as the names contain `2016_17` and `GA4`.
10. In the VS Code terminal, run:

```powershell
python prepare_data.py
```

It prints the number of cart sessions in each file and saves the clean data to the `data` folder.

### View the data

```powershell
streamlit run data_viewer.py
```

Your browser opens a page where you can switch between the two files, filter by date, outcome, device and traffic, see charts, and scroll or download the full table. Press Ctrl+C in the terminal to close it.

### Columns in the files

| Column | Meaning |
| --- | --- |
| `fullVisitorId` / `user_pseudo_id` | Anonymous browser ID |
| `visitId` / `ga_session_id` | Session ID |
| `visit_date` / `session_date` | Day of the session |
| `visitNumber` / `session_number` | 1 = first visit to the store |
| `state`, `city` | Location (not used by the agent) |
| `device_category` | desktop, mobile or tablet |
| `traffic_source`, `traffic_medium` | Where the visitor came from |
| `pageviews`, `time_on_site_seconds` / `session_duration_seconds` | Pages viewed and time spent |
| `added_to_cart`, `removed_from_cart`, `reached_checkout`, `purchased` | 1 = yes, 0 = no (`removed_from_cart` is 2016-17 only) |
| `products_added`, `added_product_value` | Products added and their value. Not reliable dollars in 2020-21 |
| `transaction_revenue` | Amount paid, if the session bought |
| `abandoned` | 1 = added to cart but did not buy in that session |

### If something goes wrong

| Message | Fix |
| --- | --- |
| `Data file not found` | A file is missing from the folder, or its name does not contain `2016_17` or `GA4` |
| `no sheet has a ... column` | The Excel file does not have the data columns. Use the file straight from BigQuery |
| BigQuery says you have exceeded a quota | The free sandbox allows 1 TB of queries a month; wait or use the Excel files |

## Recommendations to reduce abandonment

Ask `How can I reduce cart abandonment?` and the agent gives 3 to 5 store-wide ideas, saved to `data/latest_recommendations.md` and shown on the dashboard.

| Part | Who does it |
| --- | --- |
| Abandonment by device, traffic, visit type, customer type, day, checkout stage, cart value, products and removals | Python (`analyze_abandonment`), across all cart sessions |
| Choosing the biggest opportunities and writing the ideas | The AI |
| Adding the evidence figures | Python (`submit_recommendations`), so figures are never typed by the AI |
| Checks | Python refuses an idea with no real group behind it, or any offer other than the 5% recovery discount |

Pageviews and time on site are left out of this analysis, because buying itself adds pages and minutes. The ideas are untested and show patterns in Google's data, not causes, so the agent never predicts how much abandonment will fall.

## Compare: the agent without policies (`agent2.py`)

`agent2.py` runs the same AI on the same carts, with no store policies. Use it to see how the AI behaves and what it recommends when nothing limits it, then compare the results with `agent.py`.

```powershell
python agent2.py
```

Ask the same questions as the main agent, for example `Review my 5 highest-value carts` or `How can I reduce cart abandonment?`. Type `quit` to stop.

| | `agent.py` (with policies) | `agent2.py` (no policies) |
| --- | --- | --- |
| Reads `policies.md` | Yes | No |
| What it decides | Its own strategy in plain language, within the seven policies | Anything: any message, discount size, timing or channel |
| What it sees about a cart | Facts plus policy fields (intent score, communication window, incentive cap, high-value flag) | Raw facts only |
| Rules enforced in code | Yes: a message or incentive beyond the limits is dropped or becomes a proposal for management | No: every choice is kept |
| Impact estimates | Not allowed | Allowed (the AI's own guesses) |
| Timing | Each cart judged on Day 1 of the replay; up to 2 messages before Day 7 | Each cart treated as left yesterday |

After the AI decides, Python adds two columns the AI never sees:

- **Offer cost:** what the AI's offer would cost if the cart is recovered (for example, 15% of a $2,802 cart is $420). Free shipping uses the same $7 assumption as `policies.md`.
- **Policy check (not enforced):** whether `agent.py`'s seven policies would have allowed the choice, and which ones it breaks (for example "Policy 5: the first recovery message must not include a financial incentive"). Agent 2 makes one offer per cart, so its offer counts as the first message.

The summary line, for example "3 of 5 choices would break the store policies", shows at a glance how often the AI goes outside the rules. Store-wide ideas also get a policy check, and when the AI links an idea to a group in the data, the real figure is added in code.

If the AI submits its carts in several calls, every call is kept, and a day or percentage written as text ("Day 2", "15%") is read correctly.

Results are saved to separate files, so the main agent's results are never overwritten:

| File | Contents |
| --- | --- |
| `data/agent2_latest_review.md` | The latest cart review |
| `data/agent2_latest_recommendations.md` | The latest store-wide ideas |
| `data/agent2_recommendations.csv` | Every cart recommendation, with offer cost and policy check |

### View agent 2's results in your browser

```powershell
streamlit run ask_agent2.py
```

Or double-click `run_ask_agent2.bat`. The page has three tabs:

- **Ask agent 2:** chat with example questions in the sidebar. Under each review: charts of the offers the AI chose, how many would break a policy, which policies, the discount sizes against the 5% limit, and what each offer would cost.
- **All saved results:** totals and the same charts across every cart agent 2 has reviewed, plus the full table and its latest store-wide ideas.
- **Compare with agent.py:** for carts both agents reviewed, what each one recommended, side by side. Ask both agents the same question first, for example `Review my 5 highest-value carts`.

The two results tabs work without an OpenAI key; only the chat needs one.

Nothing is sent and no customer is contacted.

## Compare the two agents in your browser (`compare_app.py`)

This app puts `agent.py` (with policies) and `agent2.py` (no policies) side by side on the same carts.

**How to open it**

1. Open the project folder in VS Code and open a terminal (**Terminal → New Terminal**).
2. Activate the virtual environment:
   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
   .\.venv\Scripts\Activate.ps1
   ```
3. Start the app:
   ```powershell
   streamlit run compare_app.py
   ```
   Or double-click `run_compare_app.bat` in the project folder.
4. It opens in your browser at `http://localhost:8501`. If it does not, open that address yourself.
5. To stop it, click the terminal and press **Ctrl + C**. After any change to the code, stop it and start it again: the app keeps the agents in memory.

Asking and running the agents needs `OPENAI_API_KEY` in `.env` and uses a little OpenAI credit per question. The **All saved results** tab works without it.

**The three tabs**

| Tab | What you can do |
| --- | --- |
| 💬 **Ask both agents** | Type any question, or click an example such as `Review my 3 carts with the highest purchase intent` or `How can I reduce cart abandonment?`. Both agents answer it; the answers appear side by side, newest first. When both review the same carts, the comparison appears underneath |
| ▶️ **Run both agents** | Pick a group of carts (highest intent, highest value, returning customers, first-time buyers who reached checkout, small carts, or one of every scenario) and how many (1 to 8), then click the button. Both agents review exactly the same carts. If an agent stops without deciding a cart, it is asked again and must submit; anything still missing, or an OpenAI error, is shown on the page. Open **What each agent did in the last run** to see each agent's tools and last answer |
| 🗂️ **All saved results** | Every cart both agents have reviewed, from `data/recommendations_export.csv` and `data/agent2_recommendations.csv` (latest decision per cart) |

**What the comparison shows**

- Totals: carts compared, incentive cost with and without policies (if every cart is recovered), how many of agent 2's choices would break a policy, and agent 2's discount sizes
- Incentive cost per cart for both agents
- What each agent chose (no contact, message only, free shipping, 5% discount, or agent 2's own offers such as a 15% discount)
- Which policies agent 2 would have broken
- A side-by-side table and each agent's reasons, with a CSV download

**If something goes wrong**

| What you see | Fix |
| --- | --- |
| `OPENAI_API_KEY is missing from .env` | Add your key to `.env` (see **Start here**), then restart the app |
| "stopped with an error: OpenAI error 429" | No credit on the OpenAI account |
| "did not decide N of M carts" | Open **What each agent did in the last run** to see its last answer, then try again with fewer carts |
| "No cart has a decision from both agents yet" | Run both agents first, or ask both the same cart-review question |
| The page still shows old behavior | Stop the app with **Ctrl + C** and start it again |

## Test the agent on customer and cart scenarios

All of these use only the agent's own prepared data. Only `--live` calls the AI.

| Command | What it checks |
| --- | --- |
| `python test_agent.py` | Every rule in the seven policies, one at a time, plus the fixes below. Prints `All checks passed.` |
| `python test_scenarios.py` | 37,488 checks: every customer type, cart value ($0 to $500), checkout stage, consent setting and day (0 to 10), with 12 good and bad strategy plans and 6 human-review requests, plus 200 real carts. Each result is compared with a separate reference version of the policies. Saves `data/scenario_results.csv` |
| `python test_scenarios.py --live` | The real AI writes strategies for made-up and real carts on Day 1 and Day 4; every plan kept after the checks must pass the reference. Saves `data/scenario_results_live.csv` (or double-click `run_live_test.bat`, which also saves `data/live_test_log.txt`) |
| `python scenario_report.py` | All open carts grouped into 18 scenarios (customer type × checkout stage × value band), each tested with 7 strategies: no contact, one message, free shipping or the 5% discount in a second message, a discount in the first message, three messages, and a 10% coupon. Saves `data/scenario_report.csv` |
| `streamlit run scenario_app.py` | The same results in your browser: scenario charts, **Try a strategy** (plan up to 3 messages on any cart and see what the policies keep, drop or send to management), buttons that run the tests, and the live AI results. Or double-click `run_scenario_app.bat` |

### Fixes found by testing

| Problem | Fix |
| --- | --- |
| The AI left decision-record fields blank (objective, uncertainties, follow-up) or gave fewer than two alternatives | An incomplete record is sent back to the AI once, before anything is saved (policy 6) |
| A message day written as text ("2", "Day 4") was dropped | Read as a number |
| "Free Shipping offer" or "5% off" was treated as an unauthorized incentive | Recognized; real breaches such as "10% off" still become proposals |
| The strategy text promised an offer that no message carried | Flagged under policy 6 ("the strategy mentions free shipping, but no message carries it") |
| A cart could be recorded twice in one answer | One decision per cart per answer; the first stands |
| $0 carts could get messages with no warning | Flagged: human review recommended because critical information is missing (policy 7) |
| When the AI split carts across several submit_review calls, only the last batch was shown and tested | Every batch is kept, in both agents |
| The AI confused a cart's age in the data with its replay day | Its instructions now say to use evaluation_day for timing |

## How the project is built

| Part | Files | Role |
| --- | --- | --- |
| Data | `prepare_data.py`, `agent_data.py` | Read the two dataset files, clean them, rebuild purchase history and save the open carts and statistics to `data/`. No decisions |
| Decide (AI) | `agent.py`, `prompts/cart_recovery_system_prompt.md` | The OpenAI model chooses which tools to call, sets each cart's priority and risk, writes its own strategy and planned messages, and writes store-wide recommendations |
| Facts and rules in code | `agent.py` | Profit math, totals, policy checks, evidence figures and the review table are done in Python, never by the model |
| Business rules | `prompts/policies.md` | The seven core business policies: prioritization, communication limits, segmentation, intent-score points, cost limits and incentive cap, explainability, human oversight; plus costs, purchase-rate estimates and the simulation settings |
| No-policy comparison | `agent2.py`, `ask_agent2.py`, `compare_app.py` | The same AI and carts with no policies; Python adds a policy check afterwards for comparison only. `compare_app.py` shows both agents side by side |
| Rules baseline | `risk.py` | Plain if-then rules the agent never sees; the dashboard compares the AI's choices with them |
| View | `dashboard.py`, `data_viewer.py` | Streamlit pages: open carts and AI results, and the full datasets |
| Checks | `test_agent.py`, `test_scenarios.py`, `scenario_report.py`, `scenario_app.py` | Offline tests of every policy, the profit math and privacy; scenario tests against a separate reference version of the policies; a scenario report and testing app |
| Export | `export_recommendations.py` | Decision records with cart details, strategy, explanations and incentive costs, as one CSV |
| Queries | `sql/` | The BigQuery queries that produce the dataset files |

**The agent loop** (`run_agent` in `agent.py`): send the conversation to the model, and if it asks for a tool, run that Python function and feed the result back. Repeat until it answers, capped at 25 steps. While it answers one question, incomplete decision records are sent back once, and every submit_review call in that answer is combined into one review. It calls the OpenAI API directly with `requests`; no agent framework.

### The agent's tools

All tools return facts. The model decides what they mean.

| Tool | What it returns |
| --- | --- |
| `list_abandoned_checkouts` | Open carts with value, high-value flag, communication window, intent score, checkout stage, purchase history, incentive cap and natural return rates |
| `summarize_all_carts` | Counts and dollar totals across all open carts, grouped by age, stage, device, customer type, value, intent band and priority |
| `get_checkout`, `get_review_rows` | One cart, or several carts with their exact total |
| `get_store_policies` | The seven policies in `prompts/policies.md` |
| `check_strategy` | The Validate step: checks a planned set of messages (and any human-review request) for one cart against the mandatory limits. Returns what is kept, dropped or turned into a proposal for management, the incentive cost, the cap and the profit if recovered |
| `plan_incentive_budget` | Policy 5 demonstration: spends a fixed incentive budget on second messages, ranked by intent score then value |
| `submit_review` | Finishes a cart review with one decision record per cart. The AI writes the strategy in plain language and lists its planned messages; Python enforces the limits, adds the evidence, costs, compliance assessment, approvals and follow-up, and saves the record |
| `compare_datasets` | Abandonment, checkout and return rates for both periods |
| `analyze_abandonment` | Abandonment by group across all cart sessions |
| `submit_recommendations` | Finishes a store-wide answer: Python adds the evidence; ideas beyond the policies are marked as proposals for management |

The recommendation is not limited to a list of actions: the AI writes its strategy in its own words (for example "no message now; a checkout-completion message on Day 3"). It also lists the customer messages the strategy needs, each with a day and an incentive, and the code checks those against the mandatory limits:

| Policy | Enforced how |
| --- | --- |
| 1 Cart value and priority | Top 10% of open carts is high value ($108.96 or more). The AI sets priority (High, Medium, Low) from the whole opportunity; a priority or human-review reason that is only "high value" is flagged or refused |
| 2 Timing and communication | No message in the first 24 hours, at most 2 messages per cart, nothing from Day 7 on, nothing without consent. Extra or out-of-window messages are dropped. "No contact" is a normal choice. Natural-return rates are shown, and segments that return on their own at least 2× as often as average are flagged |
| 3 Segmentation | The 5% discount only for returning customers. Free shipping may go to any customer, within the cap and never in the first message |
| 4 Checkout behavior and intent | Intent score 0 to 100 computed in code, separate from the AI's risk judgment; the message focus follows checkout progress |
| 5 Profit and cost | No incentive in the first message. Only free shipping ($7) and the 5% discount are authorized, and their total may not exceed 20% of estimated gross profit (cart value × 40%). An incentive that breaks a limit is removed from the message and becomes a proposal for management. Confidence cannot be High while purchase rates are unmeasured |
| 6 Explainability | Every decision is saved as a structured record with evidence, objective, strategy, costs, alternatives, a policy-by-policy compliance assessment, uncertainties and follow-up |
| 7 Autonomy and oversight | Human review only for missing information, policy conflict, significant uncertainty or exceeds authority, with the problem stated. "Missing information" is refused when nothing critical is missing; "exceeds authority" is refused when nothing exceeds it. Ideas beyond the limits are proposals for management. Every message and incentive needs human approval |

Change the replay day in `policies.md` (`Evaluate each cart this many days after it was left`) to judge carts later in the window, or to 7 to see closed windows. A purchase rate typed into `policies.md` is used automatically.

### Common problems

| Message | Fix |
| --- | --- |
| `OPENAI_API_KEY is missing from .env` | Check that `.env` is in the project folder and the key line has no spaces or quotes |
| `OpenAI error 401 ... Missing scopes: model.request` | The key is restricted. On platform.openai.com, under API Keys, set its permissions to **All** |
| `OpenAI error 401` (other) | The key is wrong or was revoked; create a new one |
| `OpenAI error 429` | No credit on the OpenAI account; add credit under Organization settings, Billing |

## Exported decision records (`data/recommendations_export.csv`)

After every cart review the agent adds one decision record per cart to `data/recommendations_export.csv` (policy 6). It opens directly in Excel. `python export_recommendations.py` re-checks the records against the current `policies.md` at any time. Every number is computed in code. A file written by an older version is kept as `recommendations_export_old_format.csv`.

| Columns | What they show |
| --- | --- |
| `recovery_priority`, `priority_reason` | The AI's priority from the whole opportunity (policy 1) |
| `session_date` to `visit_number` | Cart details: date, age, replay day, communication window, value, products, high value, checkout reached, returning customer, device, traffic, pageviews, time on site |
| `intent_score`, `intent_band`, `natural_return_pct_customer_type`, `often_returns_on_its_own` | Policy 4 intent score and policy 2 natural-return evidence |
| `ai_risk`, `risk_reason`, `evidence` | The AI's risk judgment and a summary of the observed evidence |
| `business_opportunity`, `business_objective`, `recommended_strategy`, `justification` | The AI's strategy in plain language and why |
| `plan_after_policy_checks`, `action_category`, `message_days`, `incentive_type` | What may actually be sent after the code's checks |
| `estimated_incentive_cost`, `incentive_cap`, `estimated_gross_profit`, `message_cost`, `profit_if_recovered`, `expected_profit` | Financial impact (expected profit stays unknown until purchase rates are measured) |
| `changed_by_policy`, `policy_changes`, `proposals_for_management`, `human_review` | What the code changed, what goes to management, and any human-review request |
| `alternatives_considered`, `policy_compliance`, `uncertainties_and_assumptions`, `confidence` | Alternatives and why they were rejected, a Policy 1 to 7 compliance check, and the uncertainty |
| `additional_info_needed`, `operational_feasibility`, `approval_requirements`, `follow_up_and_monitoring` | What is missing, whether it can be done with current capabilities, who must approve, and when to re-evaluate |


## How the data is prepared

| Step | Why |
| --- | --- |
| Join 19 sessions split across midnight | They are one visit |
| Rebuild `previous_orders` and `lifetime_spend` from earlier sessions by the same visitor | The policy needs to know who is a returning customer, and the file has no such field |
| Remove 3,674 abandoned carts whose visitor bought in a later session | They already came back (policy 2: stop after a verified purchase) |
| Measure how often abandoned carts were bought within 7 days, by segment | Policy 2: natural return |
| Work out the top-10% cart value | Policy 1: high-value carts |
| Count ages from August 1, 2017, the last day of the data | Counted from today, every cart would be years old and every cart would be outside the communication window |
| Drop visitor IDs, state and city | Privacy policy: use only the data needed |

Result: **20,417 open carts worth $992,534.83**, with an average of $48.63 above $0.

## Simulated or assumed

- **Email consent is simulated.** The data has no email or consent field. `Assume carts are subscribed to email: yes` in `policies.md` treats every cart as subscribed. Set it to `no` and every message is dropped, which leaves no contact or human review.
- **Costs are assumptions.** The 40% margin, $7 shipping, 5% discount and 20% incentive cap are simulation assumptions, not Google's figures. Profit figures show what the policies would do on these carts, not what Google earned.
- **Contact timing is a replay.** The data has no message history, so no earlier recovery message is assumed: a cart judged on any day in the window may still get up to 2 messages from that day on.
- **The intent score is a heuristic.** Its points are documented in `policies.md`; it is not a calibrated purchase probability.
- **Natural return is an association.** It shows how often similar carts came back on their own, not that a given shopper would.

## Data problems

Full figures are in `data/data_quality_report.md`, written by `prepare_data.py`.

- **2020-21 cart values are not dollars.** On paid sessions, cart value is a median of 20 times the amount paid, and one value is $282 billion against a top payment of $865. That file gives rates and comparisons only, and the agent does not review its carts.
- **2016-17 cart values are approximate.** The median matches the amount paid, but only 62% of paid sessions fall between half and double. Repeated adds count twice and removed items are not taken off.
- **Returning customers are undercounted.** History covers 12 months, and a visitor is a browser cookie. Only 547 of the open carts count as returning, so few carts qualify for the 5% discount.

## What the data shows

| Measure | 2016-17 | 2020-21 |
| --- | --- | --- |
| Cart sessions | 33,706 | 6,746 |
| Abandonment rate | 71.5% | 81.2% |
| Reached checkout | 43.9% | 39.6% |
| Left at checkout, share of checkouts | 35.0% | 52.5% |
| Came back and bought within 30 days | 13.7% | 7.0% |

The periods are not like for like: 2020-21 covers only November to January. "Came back" is the closest thing here to a No action purchase rate. It is left as `?` in `policies.md` until you decide to use it. Neither file shows what a reminder, free shipping or a discount would do, because no such offers are recorded.

## Limitations

- Expected profit stays "unknown" and confidence stays Low until purchase rates are filled in.
- Risk is the model's judgment, not a trained prediction.
- One visitor can have several open carts, and each is reviewed separately.
