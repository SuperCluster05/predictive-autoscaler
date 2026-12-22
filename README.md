# Predictive Auto-Scaler (Team Eigen-Scalers)

A small system on AWS that watches website traffic, forecasts it 3 minutes ahead with an XGBoost model (30 minutes of the replayed traffic), and changes the number of servers before the traffic arrives, without going over a cost limit. A fallback alarm on AWS takes over if our controller is slow or stops.

> **About this fork.** This is a team project (Team Eigen-Scalers, M.Tech CSE, TIET), forked from [whiteblaze1/Predictive_Auto_Scaler](https://github.com/whiteblaze1/Predictive_Auto_Scaler). Credits for each member are in [Section 12](#12-team-and-credits).
>
> **My part (Abhijeet Singh): the XGBoost forecasting engine.**
> - Built the training notebook [`Code/model/XGBOOST_REGRESSOR.ipynb`](Code/model/XGBOOST_REGRESSOR.ipynb): NASA-HTTP per-minute traffic grouped into 10-minute windows, 16 features from the last 6 windows, trained on July 1995 and tested on unseen August 1995.
> - Compared it fairly with simpler methods on the August test set (3 windows ahead): **MAE 71.55** vs 97.90 for a straight-line trend (**27% lower**) and 73.81 for a 6-window moving average (3% lower).
> - Exported the models (`xgb_forecast_ahead3.json`, `xgb_forecast_ahead4.json`) that the controller loads through `forecast()` in [`Code/Actuator/s2_decide.py`](Code/Actuator/s2_decide.py).
> - The gain over the moving average is small; Section 3 explains why the system stays safe anyway (immediate scale-up, cost cap, fallback alarm).

![Architecture](docs/architecture.png)

**What is in it**

Everything runs on real AWS (an Application Load Balancer, an Auto Scaling group of EC2 servers, CloudWatch, SNS and Budgets), and the whole setup is made and deleted with Terraform so nothing keeps charging after a run.

- A Python controller (Boto3) that reads the traffic every minute, forecasts it, checks the cost cap and then scales.
- In our best run (Run 6) it handled 184,959 requests with 0 failures and went from 1 server up to 4 and back to 1, using about 32% fewer server-minutes than keeping 4 servers on the whole time.
- Safety does not depend on the forecast alone: the server count never goes below what the current traffic needs, there is a cap of 5 servers, and a separate CloudWatch alarm (plus a $5 budget alert) works even if our controller stops.
- A Streamlit dashboard to watch it, with 73 pytest tests.

The full project report is in [docs/SPM_Report_Predictive_Auto-Scaler.pdf](docs/SPM_Report_Predictive_Auto-Scaler.pdf) (62 pages, with the requirements, diagrams, estimation, schedule, earned value, risks and test cases).

It is an experimental prototype, not a production system. It was built as the project for PCS111 Software Project Management (M.Tech CSE). The traffic is not real: we replay one day of the public NASA web server log (10 Aug 1995) against a test website we deploy ourselves.

---

## 1. What it does

Every minute a Python controller does five things in order:

| Step | File | What happens |
|---|---|---|
| s1 | `Code/Actuator/s1_read_traffic.py` | Reads the last 6 traffic windows from the load balancer metrics in CloudWatch |
| s2 | `Code/Actuator/s2_decide.py` | An XGBoost model forecasts traffic 3 windows ahead and turns it into a server count (24 requests/s per server counts as safe) |
| s3 | `Code/Actuator/s3_gate.py` | Cost gate: cuts the server count down to the allowed limit |
| s4 | `Code/Actuator/s4_scaler.py` | Changes the Auto Scaling group with Boto3. Adds servers at once, removes them one at a time and only after 3 lower decisions in a row |
| s5 | `Code/Actuator/s5_logbook.py` | Writes one row to `Code/logs/decisions.csv` (11 columns) |

`Code/run_controller.py` joins the five steps into one loop. A Streamlit dashboard reads the same log file and shows traffic, forecast, servers and cost.

**Time scale.** The replay runs 10 times faster than the original day: 1 real minute plays 10 NASA minutes, and one "window" is 10 NASA minutes. Traffic is multiplied by 5.5 so one server is not enough. Looking 3 windows ahead is about 3 real minutes. A new server needs about 78 seconds to boot and CloudWatch reports traffic about 2 minutes late, so roughly 3.3 minutes would be needed to be fully ahead. The 3 windows come close to that but fall a little short.

## 2. Safety and cost controls

These are separate layers and they do different jobs.

- **Cost cap (s3 gate).** A limit on the number of servers, not on money. The hard cap is `max_servers_allowed = 5` in `Code/config/settings.toml`. A lower live limit can be typed into the dashboard's "max servers" box. It is saved in `Code/config/max_servers.txt` and read again every loop. Blocked decisions are marked `gate_blocked` in the log.
- **Auto Scaling group maximum (Terraform).** Set to the same 5 as the hard cap, so AWS itself will never start more, even if something else asks.
- **Fallback alarm (Terraform).** A CloudWatch alarm on requests per server (metric `RequestCountPerTarget`). If it is over 1,800 a minute for 2 minutes in a row, a step-scaling policy adds 1 server (2 servers if it is over 2,040), and an email is sent through SNS. It runs on AWS, so it still works if our controller is stopped. The line is set above the controller's safe line (1,440 a minute) and below the real maximum of a server (about 2,040), because at 1,440 the alarm and the controller fought each other in Runs 2 to 4.
- **Budget alert (Terraform).** A monthly AWS budget of $5 that emails at 80% of the amount spent and at 100% of the amount forecast.

The cap limits how high the controller can go. The alarm protects the site if the controller is too slow or has stopped.

## 3. Results

Six full replays were made on AWS (Runs 1 to 6). Run 7 and Run 8 were stopped by hand before the scale-down at the end (Run 8 was run live during the project evaluation on 30 Nov 2026).

| Item | Result |
|---|---|
| Run 6 (final code, full day) | 184,959 requests, 0 failures, servers went 1 up to 4 and back to 1 |
| Run 6 control loop | 3.4 s on average per loop |
| Run 6 cost | about $0.18 for 73 real minutes (servers x $0.040/h + $0.042/h fixed, from the 26 Oct 2026 AWS bill; the real bill can differ) |
| Run 6 saving | 199 server-minutes instead of 292 if the peak (4 servers) had stayed on all the time: about 32% fewer server-minutes, about 25% lower total cost |
| Run 8 (live, 30 Nov) | 161,223 requests, 0 failures, servers 1 up to 4; loop time 5.2 s on average |
| Forecast error (MAE, during replay) | Run 3: 18.2%, Run 6: 20.1%, Run 7: 18.7%. Over the whole log (including the idle minutes after the replay ends) Run 6 is 29.9% |
| Offline model check | about 19.8% WMAPE on the 3-windows-ahead model |
| Dashboard tests | 73 pytest tests pass |
| Max-servers test (Run 6) | Limit lowered from 5 to 3 to 2 and back to 5 during the run, and the controller followed each change |

**Limits worth knowing.**

- The forecast is only slightly better than reusing the current traffic value. In a quick check at 3 windows ahead, its error was about 10% lower in Run 3, 4% lower in Run 6, level in Run 5 and slightly higher in Run 7, and it clearly anticipated only a minority of the big rises. The safety comes from the whole design (immediate scale-up, the cap and the alarm), not from the forecast alone.
- When traffic stops suddenly, the forecast stays high for a few minutes before it falls. That costs a few extra server-minutes. It does not cause failed requests.
- The data is one 1995 log replayed at a higher speed on a sandbox of at most 5 small servers. It shows the method works end to end. It is not proof for real production traffic.

## 4. Folder map

| Folder | Contents |
|---|---|
| `Code/Actuator` | The five controller steps (s1 to s5) |
| `Code/config` | `settings.toml` (all settings) and `max_servers.txt` (live limit) |
| `Code/model` | The two trained XGBoost files (3 and 4 windows ahead) and the training notebook |
| `Code/Data` | July and August per-minute traffic, the data preparation notebook |
| `Code/infra` | Terraform: network, load balancer, Auto Scaling group, fallback alarm, budget |
| `Code/loadtest` | Locust replay script and the visitor file |
| `Code/dashboard` | Streamlit dashboard and its tests |
| `Code/webapp` | The small Flask test website that runs on the servers |
| `Code/tools` | Helper scripts (boot-time measurement, group checks) |
| `Code/logs` | `decisions.csv` for the current run (moved to Evidence after each run) |
| `Evidence` | Saved decision logs and Locust results for Runs 1 to 8, plus screenshots |
| `Diagrams` | Use case diagram, DFDs and deployment diagrams (some September designs still show SQLite and CloudFormation, which were later replaced by a CSV log and Terraform) |
| `docs` | Architecture image and the full project report (PDF) |

## 5. Python libraries

Boto3 talks to AWS. XGBoost (with scikit-learn) does the forecast. Pandas and NumPy handle the data. Streamlit and Plotly make the dashboard. Locust replays the traffic. Flask is the test website. Pytest runs the tests. Settings are read with the built-in `tomllib`. All versions are in `requirements.txt`.

## 6. Try it without AWS

You can look at the saved runs on any computer with Python 3.11 or newer. It needs no AWS account and costs nothing.

```powershell
cd <project>; python -m venv .venv; .venv\Scripts\Activate.ps1; pip install -r requirements.txt
cd Code; streamlit run dashboard\app.py
```

When the dashboard opens, pick a saved run (for example Run 6) instead of Live mode. It reads `Evidence/Run6_decisions.csv`. The dashboard tests run with `python -m pytest dashboard -q`.

## 7. Setup (once on a new computer)

You need Python 3.11 or newer (3.12 is used below), Terraform and the AWS CLI, and an AWS account you are allowed to create resources in. Replace `<project>` with the folder where you put the project. The commands below are for Windows PowerShell. On a Mac the steps are the same, with `.venv-mac` for the Python environment.

```powershell
# allow local scripts (once per Windows user)
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned -Force

# install the tools, then close and reopen PowerShell
winget install -e --id Python.Python.3.12; winget install -e --id Hashicorp.Terraform; winget install -e --id Amazon.AWSCLI

# Python environment and packages
cd <project>; python -m venv .venv; .venv\Scripts\Activate.ps1; pip install -r requirements.txt

# Terraform plugins
cd <project>\Code\infra; terraform init
```

Then sign in to AWS and set the profile name and region (ap-south-1, Mumbai) in `Code/config/settings.toml` under `[aws]`. AWS sign-in has to be repeated in every new terminal session.

Put your own email address in `Code/infra/terraform.tfvars` as `alert_email`. Both the fallback alarm and the budget alert use it. After the first `terraform apply`, AWS sends a confirmation email, and you must click "Confirm subscription" once or the alarm emails will not arrive. Sign in with your own AWS profile (for example `aws configure sso` or `aws login`) and put that profile name in `settings.toml` and in `Code/infra/01_network.tf`.

Check that it works:

```powershell
# the model should print 2201, and the dashboard tests should all pass
cd <project>\Code; ..\.venv\Scripts\Activate.ps1
python -c 'from Actuator.s2_decide import forecast; print(forecast([1650,1760,1925,2200,2310,2640], 3))'
python -m pytest dashboard -q
```

## 8. Run a full replay

Use four PowerShell windows. Change `N` to the run number.

```powershell
# Window 1: build the sandbox (type yes), then open the website
cd <project>\Code\infra; terraform apply; start (terraform output -raw website_url)

# Window 2: start the controller
cd <project>\Code; ..\.venv\Scripts\Activate.ps1; python run_controller.py

# Window 3: dashboard (Live mode, with the max servers box in the sidebar)
cd <project>\Code; ..\.venv\Scripts\Activate.ps1; streamlit run dashboard\app.py

# Window 4: start the NASA replay about 1 minute after the controller
$N=9; cd <project>\Code\loadtest; ..\..\.venv\Scripts\Activate.ps1
locust -f run_replay.py --headless -H (terraform '-chdir=..\infra' output -raw website_url) --csv results_run$N --csv-full-history
```

When the servers are back to 1, stop the controller and dashboard with Ctrl + C and save the logs:

```powershell
$N=9; cd <project>\Code
Move-Item logs\decisions.csv ..\Evidence\Run${N}_decisions.csv
mkdir ..\Evidence\Run${N}_locust; Copy-Item loadtest\results_run${N}_*.csv ..\Evidence\Run${N}_locust
```

In the dashboard, "Live" follows the current run. Saved mode opens any `Evidence/RunN_decisions.csv`.

Two Windows tips: if the controller or Locust window freezes, click the window and press Esc (QuickEdit "Select" mode pauses programs), and turn QuickEdit off in the window's Properties. Also keep `-chdir` in single quotes as shown, or PowerShell splits it.

## 9. Tear down (always)

The sandbox costs money while it is up, roughly $0.042 an hour fixed plus about $0.04 per server per hour. Destroy it when you finish:

```powershell
cd <project>\Code\infra; terraform destroy
```

Type `yes` when asked. Then check in the AWS console that no servers, load balancers or elastic IPs are left.

## 10. Things to keep private

`Code/infra/terraform.tfstate` and its backup contain AWS account details. Do not share them, upload them or commit them. Also keep AWS login details and profile names out of anything you send around.

## 11. Notes and known issues

- The test website has a home page that does a little work on each request (so the servers get busy) and a `/health` page that the load balancer uses to check a server is alive.
- `terraform output` prints the AWS account ID. Do not paste its output into messages or documents.
- The Locust files saved for Run 7 are named `results_run6_*` because the Locust command was not changed before that run. The folder `Evidence/Run7_locust` is still the right one for Run 7.
- Dashboard tests are in `Code/dashboard/tests`: data loading, metrics, the decision table, formatting and the max servers file.

## 12. Team and credits

Team Eigen-Scalers, M.Tech CSE, Thapar Institute of Engineering and Technology (PCS111 Software Project Management, 2026).

| Member | GitHub | Main work |
|---|---|---|
| Abhishek Khosla | [@whiteblaze1](https://github.com/whiteblaze1) | Architecture, Terraform sandbox (network, load balancer, Auto Scaling group, fallback alarm, budget), controller loop and Boto3 scaler, cost gate, data preparation, Flask test site, Locust replay, integration and all AWS test runs, documentation |
| Abhijeet Singh | [@SuperCluster05](https://github.com/SuperCluster05) | XGBoost forecasting model and training notebook: 16 features from the last 6 traffic windows, trained models for 3 and 4 windows ahead, and the comparison with simpler methods ([details and results](Code/model/README.md)) |
| Sukhman Singh | | Forecasting model work with Abhijeet |
| Abhinav Kumar | | Streamlit dashboard and its pytest tests |

Traffic data: NASA-HTTP web server logs, July and August 1995, from the Internet Traffic Archive (https://ita.ee.lbl.gov/html/contrib/NASA-HTTP.html), also on Kaggle as `adchatakora/nasa-http-access-logs`. The raw logs are not in this repository because of their size; the per-minute counts made from them are in `Code/Data`.
