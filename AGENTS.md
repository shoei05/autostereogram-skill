# AGENTS.md

このリポジトリで単眼立体視（オートステレオグラム／平行法・交差法）の画像生成や検証を依頼されたら、最初に `SKILL.md` を読んで手順と設計ルールに従ってください。

- 生成スクリプト: `scripts/generate_stereogram.py`
- 独立復元・検証スクリプト: `scripts/verify_stereogram.py`
- 出力は必ず完成PNG・答え合わせ画像（または奥行きマップ）・独立復元画像の3点セットで確認する。
