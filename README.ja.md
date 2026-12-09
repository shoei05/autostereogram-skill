# autostereogram-skill

[English (README.md)](README.md) | 日本語

単眼立体視（オートステレオグラム／マジカルアイ形式）の画像を、**ずれ・二重像（ゴースト）が出ない条件で生成し、独立した復元器で検証する**ためのスキルと Python スクリプト集です。

Antigravity・Claude Code・Codex などのエージェントにこのリポジトリの URL を渡して「これに従って画像を生成してください」と頼むだけで、奥行きマップの作成から生成・独立検証まで同じ品質で再現できます。

## AI エージェントでの使い方

### Antigravity / Claude Code / Codex に URL を渡す

チャット欄に以下のように入力します。

```text
https://github.com/shoei05/autostereogram-skill に従って、〇〇の単眼立体視画像（平行法）を生成し、答え合わせ画像と独立復元画像も一緒に作ってください。
```

### リポジトリをクローンして使う

このリポジトリは `.agents/skills/autostereogram/SKILL.md` と `AGENTS.md` を含んでいます。クローンしたフォルダで Antigravity・Claude Code・Codex を開くと、手順が自動で読み込まれます。

```bash
git clone https://github.com/shoei05/autostereogram-skill.git
cd autostereogram-skill
```

## きれいな立体視画像を作るための 6 つの注意点

画像生成 AI だけで立体視を作ろうとしたり、単純な横ずらしプログラムで書いたりすると、像が横へずれたり、重なった境界が二重に見えたりします。試行錯誤と原著（Thimbleby, Inglis & Witten, 1994）の確認から分かった要点は以下の 6 点です。

| 注意点 | 失敗しやすい実装 | 採用した設計 |
| --- | --- | --- |
| 1. 役割分担 | 画像生成 AI にステレオグラムを直接描かせる | 原画・輪郭だけ AI や図形で作り、ステレオグラム化は Python で計算する |
| 2. 奥行きマップ | 重なる物体を別々にステレオグラム化して合成する | いちばん手前に見える面だけを 1 枚のグレースケール奥行きマップに統合する |
| 3. 対応点の配置 | 左から右へ片側コピー（`out[x] = out[x - P + d]`） | 原画位置を中心にした左右対称配置（`left = x - s // 2`, `right = left + s`） |
| 4. 遮蔽処理 | 隠れた面の対応点もそのまま残す | 両眼それぞれで最も手前の面だけを採用し、見えない点の対応を除外する |
| 5. 解像度と模様 | 等倍処理＋花柄など見分けやすい繰り返し模様 | 水平 4 倍の超解像で計算して縮小し、細かい粒状のランダム模様を使う |
| 6. 事後検証 | 作ったコードと同じロジックだけで確認する | 別の実装（対称中点 SAD 照合）で PNG から奥行きを復元し、ずれを数値確認する |

既定のパラメータは、**平行法・背景周期 `90 px`・最大視差 `14 px`・水平 4 倍超解像・上部ガイド点 2 個（周期 `P` 間隔）**です。

## デモ 1：富士山と雲と太陽（3 層構成・藍色の粒状模様）

本リポジトリのスクリプトで生成し、独立復元器で検証したデモです。背景（黒）→ 太陽（奥）→ 富士山（中・円錐状の丸み）→ 2 つの雲（手前）の 3 層で構成しています。

### ステレオグラム（平行法）

画像の上にある 2 つの点が 3 つに見え、中央の点が重なる位置で焦点を合わせると立体が浮かびます。

![富士山のオートステレオグラム（平行法）](examples/demo-fuji/fuji-stereo.png)

### 答え合わせ（原画・奥行きマップ・独立復元結果）

| 原画（答え合わせ） | 入力した奥行きマップ | 独立復元器による復元結果 |
| --- | --- | --- |
| ![富士山の原画](examples/demo-fuji/fuji-art.png) | ![富士山の奥行きマップ](examples/demo-fuji/fuji-depth.png) | ![富士山の独立復元画像](examples/demo-fuji/fuji-decoded.png) |

独立復元器（`scripts/verify_stereogram.py`）での測定結果:
- 対照テスト（右へ +12 px ずらした矩形）: 検出 `+12.0 px`（相関係数 `0.9766`）
- 富士山デモの全体ずれ: `dx = 0.0 px`, `dy = 0.0 px`（相関係数 `0.9881`）
- 前景領域の平均誤差: `0.31 px`（目標視差との差が 2 px 以内の画素 `98.7%`）

## デモ 2：3 本のバナナ（重ね合わせ検証版）

3 本のバナナを奥・中・手前の 3 層に重ね、本人が目視で「完璧」と確認した版です。

| ステレオグラム（平行法） | 答え合わせ原画 | 独立復元画像 |
| --- | --- | --- |
| ![バナナのオートステレオグラム](examples/banana-bunch/banana-bunch-stereo-v4.png) | ![バナナの原画](examples/banana-bunch/banana-bunch-art.png) | ![バナナの独立復元画像](examples/banana-bunch/banana-v4-independent.png) |

## Python から直接実行する

必要なライブラリは `numpy` と `Pillow` のみです（OpenCV 不要）。

```bash
pip install -r requirements.txt
```

### 1. 富士山デモを生成する

```bash
python3 scripts/generate_stereogram.py \
  --preset fuji \
  --palette indigo \
  --out output/fuji-stereo.png \
  --save-depth output/fuji-depth.png \
  --save-art output/fuji-art.png
```

### 2. 自作の奥行きマップ（グレースケール PNG、白＝手前）から生成する

```bash
python3 scripts/generate_stereogram.py \
  --depth path/to/depth.png \
  --period 90 \
  --max-disparity 14 \
  --supersample 4 \
  --palette gold \
  --mode parallel \
  --out output/stereo.png
```

- 交差法にする場合は `--mode cross` を指定します。
- 配色（`--palette`）は `gold` / `indigo` / `forest` / `coral` / `mono` から選べます。

### 3. 独立復元器で検証する

```bash
python3 scripts/verify_stereogram.py \
  --image output/fuji-stereo.png \
  --depth output/fuji-depth.png \
  --period 90 \
  --max-disparity 14 \
  --out-decoded output/fuji-decoded.png \
  --sanity-check
```

## ファイル構成

```text
autostereogram-skill/
├── README.md                          # 使い方・注意点・デモ
├── SKILL.md                           # AI エージェント向け手順書
├── AGENTS.md                          # エージェント入口
├── .agents/skills/autostereogram/     # Antigravity 自動検出用スキル配置
│   └── SKILL.md
├── scripts/
│   ├── generate_stereogram.py         # ステレオグラム生成（NumPy + Pillow のみ）
│   └── verify_stereogram.py           # 独立復元器・ずれ測定（NumPy + Pillow のみ）
├── examples/
│   ├── demo-fuji/                     # 富士山デモ（ステレオ・原画・奥行き・復元）
│   └── banana-bunch/                  # 3 本バナナデモ（ステレオ・原画・復元）
├── requirements.txt
└── LICENSE                            # MIT License
```

## 参考文献

- Thimbleby HW, Inglis S, Witten IH. Displaying 3D images: algorithms for single-image random-dot stereograms. *Computer*. 1994;27(10):38-48. https://doi.org/10.1109/2.318576

## ライセンス

MIT License
