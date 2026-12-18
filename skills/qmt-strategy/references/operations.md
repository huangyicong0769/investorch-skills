# Prepare a local observation file

Review [the source](../assets/qmt_observation.py) and [the checker](../scripts/check_observation.py) before running the example. Set `SKILL_DIR` to the absolute directory containing this Skill and `WORKSPACE` to the intended working directory. Check the target first. The example creates a new directory and stops if it exists. Choose a distinct destination for another study.

```sh
set -eu
mkdir "$WORKSPACE/qmt-observation"
cp "$SKILL_DIR/assets/qmt_observation.py" "$WORKSPACE/qmt-observation/"
cmp "$SKILL_DIR/assets/qmt_observation.py" "$WORKSPACE/qmt-observation/qmt_observation.py"
uv run --offline --no-project python "$SKILL_DIR/scripts/check_observation.py"
cat "$WORKSPACE/qmt-observation/qmt_observation.py"
```

The checker uses the Python standard library. It runs only the reviewed asset shipped with this Skill. The byte comparison links that test to the saved copy. If you adapt the source, review it again and update the checks for the changed observations. Never run unreviewed trading code to test syntax. Use static parsing first.

Record the exit status and the reported fixture results, then hand the saved file to the operator using the [client checklist](examples.md).
