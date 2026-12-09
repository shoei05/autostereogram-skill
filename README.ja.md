# autostereogram-skill

[English (README.md)](README.md) | 日本語

**Nano Banana 3 のグレースケール奥行きマップ生成**と、ずれ・二重見えを防ぐ Python 計算（`numpy` と `Pillow` のみ）、別実装の復元検証を組み合わせて、ドラゴンやネットミームのような複雑な 3D 単眼立体視（オートステレオグラム／SIRDS）を作るスキルとスクリプト集です。

Antigravity・Claude Code・Codex にこのリポジトリの URL を渡して頼むだけで、奥行きマップの作成から生成・独立検証まで同じ品質で再現できます。

## デモ 1：3体並びドラゴンミーム（GPT / CLAUDE / 巨大 GEMINI）

Nano Banana 3 で「黒背景＋手前ほど白い 3D 奥行きマップ」を生成し、立体ラベルを重ねて `scripts/generate_stereogram.py` で平行法ステレオグラム化しました。

### ステレオグラム（平行法・金色の粒模様）

画像の上にある 2 つの点が 3 つに見え、中央の点が重なる位置で焦点を合わせると、左から GPT・CLAUDE、右側に大きく迫り出す GEMINI の 3 体のドラゴンが立体で浮かびます。

![3体並びドラゴンミームのオートステレオグラム（平行法）](examples/demo-dragon-meme/dragon-meme-stereo.png)

### 奥行きマップ（答え合わせ）と独立復元結果

| Nano Banana 3 で作った奥行きマップ（白＝手前） | 完成 PNG からの独立復元結果 |
| --- | --- |
| ![3体並びドラゴンミームの奥行きマップ](examples/demo-dragon-meme/dragon-meme-depth.png) | ![3体並びドラゴンミームの独立復元画像](examples/demo-dragon-meme/dragon-meme-decoded.png) |

独立復元器（`scripts/verify_stereogram.py`）の測定結果:
- 全体ずれ: **`dx = 0.0 px`, `dy = 0.0 px`**（相関係数 `0.9273`）
- 前景の平均誤差: **`0.81 px`**（目標視差との差が 2 px 以内の画素 **`91.5%`**）

## デモ 2：翼を広げた 3D ドラゴン（複雑な凹凸の検証）

角・牙・翼の骨組み・爪・鱗・巻いた尻尾のような複雑な形でも、Nano Banana 3 で連続的な奥行きマップを作り、左右対称・両眼遮蔽判定付きで計算するとくっきり立体になります。

| ステレオグラム（平行法） | Nano Banana 3 奥行きマップ | 独立復元画像 |
| --- | --- | --- |
| ![翼を広げたドラゴンのステレオグラム](examples/demo-dragon/dragon-stereo.png) | ![翼を広げたドラゴンの奥行きマップ](examples/demo-dragon/dragon-depth.png) | ![翼を広げたドラゴンの独立復元画像](examples/demo-dragon/dragon-decoded.png) |

全体ずれ **`dx = 0.0 px`, `dy = 0.0 px`**、相関係数 **`0.9239`**、前景平均誤差 **`0.95 px`**（2 px 以内 **`89.9%`**）。

## AI エージェントでの使い方

Antigravity・Claude Code・Codex のチャット欄に URL を貼って頼みます。

```text
https://github.com/shoei05/autostereogram-skill に従って、Nano Banana 3 で3D奥行きマップを作ってから、〇〇の単眼立体視画像（平行法）と答え合わせ画像・独立復元画像を作ってください。
```

クローンして開くと、`.agents/skills/autostereogram/SKILL.md` を Antigravity が自動で認識します。

## Nano Banana 3 への奥行きマップ生成プロンプト例

```text
Generate a 16:9 pure monochrome grayscale 3D Z-depth heightmap of <SUBJECT> on a completely flat pure pitch-black (#000000) background with at least 10% empty black margins on the left and right edges. Brightness strictly represents distance to the camera: pure white (#FFFFFF) for the closest parts jutting toward the viewer, medium gray for mid-depth, darker gray for receding parts. Smooth continuous sculpted 3D relief shading only; no color, no cast shadows, no black outlines, no text, no background clutter.
```

生成した奥行きマップを左右 95 px 以上の黒余白付き `1100 x 610` に整え、次のコマンドで生成と検証を行います。

```bash
python3 scripts/generate_stereogram.py \
  --depth path/to/depth.png \
  --period 90 --max-disparity 15 --supersample 4 \
  --palette gold --mode parallel \
  --out output/stereo.png

python3 scripts/verify_stereogram.py \
  --image output/stereo.png \
  --depth path/to/depth.png \
  --period 90 --max-disparity 15 \
  --out-decoded output/decoded.png \
  --sanity-check
```

## きれいな立体視画像を作るための 6 つの注意点

| 注意点 | 失敗しやすい実装 | 採用した設計 |
| --- | --- | --- |
| 1. 役割分担 | 画像生成 AI にステレオグラムを直接描かせる | Nano Banana 3 は奥行きマップ（白黒）生成に使い、視差は Python で計算する |
| 2. 奥行きマップ | 重なる物体を別々にステレオグラム化して合成する | いちばん手前に見える面だけを 1 枚の高さ地図に統合する |
| 3. 対応点の配置 | 左から右へ片側コピー（`out[x] = out[x - P + d]`） | 原画位置を中心にした左右対称配置（`left = x - s // 2`, `right = left + s`） |
| 4. 遮蔽処理 | 隠れた面の対応点もそのまま残す | 両眼それぞれで最も手前の面だけを採用し、見えない点の対応を除外する |
| 5. 解像度と模様 | 等倍処理＋花柄など見分けやすい繰り返し模様 | 水平 4 倍の超解像で計算して縮小し、細かい粒状のランダム模様を使う |
| 6. 事後検証 | 作ったコードと同じロジックだけで確認する | 別の実装（対称中点 SAD 照合）で PNG から復元し、ずれを数値確認する |

## そのほかのデモ（富士山・3 本バナナ）

- **富士山 3 層デモ**（AI 不要、Python 単体 `--preset fuji`）: `examples/demo-fuji/`（`dx = 0.0 px`、相関係数 `0.9881`、2 px 以内 `98.7%`）
- **3 本のバナナ**: `examples/banana-bunch/`

## 参考文献・ライセンス

- 解説記事（日本語）: https://shoei05.com/articles/3073/

- Thimbleby HW, Inglis S, Witten IH. Displaying 3D images: algorithms for single-image random-dot stereograms. *Computer*. 1994;27(10):38-48. https://doi.org/10.1109/2.318576
- **MIT License**
