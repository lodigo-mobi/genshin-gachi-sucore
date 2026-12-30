name: Update character data

on:
  schedule:
    - cron: '17 3 * * *'      # 毎日 12:17 JST
    - cron: '5 2-11/3 * * 3'  # 水曜（アップデート日が多い）は3時間おき
  workflow_dispatch:           # Actionsタブから手動実行

permissions:
  contents: write

concurrency:
  group: update-characters
  cancel-in-progress: false

jobs:
  update:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - name: Build data/characters.json
        run: python scripts/update_characters.py
      - name: Commit if changed
        run: |
          if [ -n "$(git status --porcelain data/characters.json)" ]; then
            git config user.name "github-actions[bot]"
            git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
            git add data/characters.json
            git commit -m "chore: update character data"
            git push
          else
            echo "No changes"
          fi
