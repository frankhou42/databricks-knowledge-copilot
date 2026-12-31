"""Starts the notebooks and the app in a Databricks workspace from this computer.

    export DATABRICKS_HOST=https://<your workspace>.cloud.databricks.com
    uv run python scripts/workspace.py login                 # once; opens the browser
    uv run python scripts/workspace.py run 00_check
    uv run python scripts/workspace.py run 04_evaluate split=heldout --ref frozen-v1
    uv run python scripts/workspace.py fetch heldout-1234567 results
    uv run python scripts/workspace.py deploy --ref deploy

A notebook runs as a job that takes the code from GitHub at one commit. So a run can't contain
changes that nobody can see. No password or token is read or stored here: the Databricks SDK keeps
the browser sign-in in its own folder.
"""

import argparse
import json
import os
import subprocess
import sys
from datetime import timedelta
from pathlib import Path

from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import NotFound
from databricks.sdk.service import apps, jobs

from copilot import config

ROOT = Path(__file__).parents[1]
REPO = "https://github.com/frankhou42/databricks-knowledge-copilot"
APP = "copilot"


def workspace() -> WorkspaceClient:
    if not os.environ.get("DATABRICKS_HOST"):
        sys.exit("Set DATABRICKS_HOST to the address of your workspace first.")
    return WorkspaceClient(auth_type="external-browser")


def commit_of(ref: str) -> str:
    """The commit of a tag or branch. It has to be on GitHub, because the job takes it from there."""

    def git(*args):
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.strip()

    commit = git("rev-parse", "--verify", f"{ref}^{{commit}}")
    git("fetch", "--quiet", "--tags", "origin")
    if not commit or not git("branch", "--remotes", "--contains", commit):
        sys.exit(f"{ref} isn't on GitHub yet. Push it first.")
    return commit


def run(w: WorkspaceClient, notebook: str, settings: dict, ref: str) -> None:
    commit = commit_of(ref)
    if notebook in ("03_smoke", "04_evaluate", "05_live_tests"):
        settings = {"commit": commit, "model": config.CHAT, **settings}
    task = jobs.SubmitTask(
        task_key="run",
        notebook_task=jobs.NotebookTask(notebook_path=f"notebooks/{notebook}", base_parameters=settings,
                                        source=jobs.Source.GIT),
    )  # fmt: skip
    code = jobs.GitSource(git_url=REPO, git_provider=jobs.GitProvider.GIT_HUB, git_commit=commit)
    wait = w.jobs.submit(run_name=f"{notebook} {commit[:7]}", git_source=code, tasks=[task])
    print(f"{notebook} at {commit[:7]}: run {wait.run_id}", flush=True)
    failed = None
    try:
        wait.result(timeout=timedelta(hours=3))
    except Exception as e:
        failed = e
    done = w.jobs.get_run(wait.run_id)
    # The SDK raises only when Databricks itself had a problem, not when the notebook failed.
    if not failed and done.state.result_state != jobs.RunResultState.SUCCESS:
        failed = done.state.result_state
    out = w.jobs.get_run_output(done.tasks[0].run_id)
    if failed:
        sys.exit(f"failed: {out.error or failed}\n{(out.error_trace or '')[-3000:]}")
    text = out.notebook_output.result if out.notebook_output else ""
    try:
        text = json.loads(text)
        print(text.pop("table", "") if isinstance(text, dict) else "")
        text = json.dumps(text, indent=2)
    except (TypeError, ValueError):
        pass
    print(text)


def fetch(w: WorkspaceClient, folder: str, to: Path) -> None:
    to.mkdir(parents=True, exist_ok=True)
    for name in ("raw.jsonl", "manifest.json", "judge.jsonl"):
        try:
            data = w.files.download(f"{config.VOLUME}/{folder}/{name}").contents.read()
        except NotFound:
            print(f"{name} isn't there")
            continue
        (to / name).write_bytes(data)
        print(to / name, len(data))


def deploy(w: WorkspaceClient, ref: str) -> None:
    commit = commit_of(ref)
    me = w.current_user.me().user_name
    experiment = w.experiments.get_by_name(f"/Users/{me}/copilot-eval").experiment.experiment_id
    uc, right = apps.AppResourceUcSecurable, apps.AppResourceUcSecurableUcSecurablePermission
    kind = apps.AppResourceUcSecurableUcSecurableType
    resources = [
        apps.AppResource("index", uc_securable=uc(config.INDEX, kind.TABLE, right.SELECT)),
        apps.AppResource("model", serving_endpoint=apps.AppResourceServingEndpoint(
            config.CHAT, apps.AppResourceServingEndpointServingEndpointPermission.CAN_QUERY)),
        apps.AppResource("experiment", experiment=apps.AppResourceExperiment(
            experiment, apps.AppResourceExperimentExperimentPermission.CAN_EDIT)),
    ]  # fmt: skip
    app = apps.App(name=APP, description="Answers from the Zephyr documents, with sources",
                   resources=resources,
                   git_repository=apps.GitRepository(url=REPO, provider="gitHub"))  # fmt: skip
    try:
        w.apps.get(APP)
        w.apps.update(APP, app)
        w.apps.start_and_wait(APP)
    except NotFound:
        w.apps.create_and_wait(app)
    done = w.apps.deploy_and_wait(APP, apps.AppDeployment(git_source=apps.GitSource(commit=commit)))
    print(done.status, w.apps.get(APP).url)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="what", required=True)
    sub.add_parser("login")
    r = sub.add_parser("run")
    r.add_argument("notebook", choices=sorted(f.stem for f in (ROOT / "notebooks").glob("0*.py")))
    r.add_argument("settings", nargs="*", help="such as split=heldout")
    r.add_argument("--ref", default="HEAD")
    f = sub.add_parser("fetch")
    f.add_argument("folder")
    f.add_argument("to", type=Path)
    d = sub.add_parser("deploy")
    d.add_argument("--ref", default="deploy")
    a = p.parse_args()
    w = workspace()
    if a.what == "login":
        w.current_user.me()
        print("You are signed in.")
    elif a.what == "run":
        run(w, a.notebook, dict(s.split("=", 1) for s in a.settings), a.ref)
    elif a.what == "fetch":
        fetch(w, a.folder, a.to)
    else:
        deploy(w, a.ref)


if __name__ == "__main__":
    main()
