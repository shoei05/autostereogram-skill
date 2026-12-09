---
name: autostereogram
description: >-
  Generate and independently verify single-image autostereograms (SIRDS / parallel-view or cross-eye 3D hidden images)
  from depth maps, layered silhouettes, or built-in presets. Use when asked to create a stereogram, Magic Eye image,
  or 3D hidden-picture illustration, or when pointed to this repository URL.
---

# Autostereogram (SIRDS) Generation & Verification Skill

単眼立体視（オートステレオグラム／いわゆるマジカルアイ形式）の画像を、ずれや二重像（ゴースト）が出ない条件で生成し、独立した復元器で検証する手順です。

## 基本原則（やってはいけないこと）

1. **画像生成AIだけでステレオグラムを直接描かせない。** 拡散モデルや画像生成LLMは画素単位の反復周期・視差を保てず、立体が崩れる。画像生成AIを使う場合は「輪郭・原画（シルエットや奥行きマップの元絵）」だけに使い、ステレオグラム化は必ずプログラムで行う。
2. **左から右へ単純コピーする実装を使わない。** `out[x] = out[x - P + d]` のような片側参照は、像が半周期近く横へずれたり、重なり境界で二重像が出たりする。
3. **重なり合う物体を別々にステレオグラム化して合成しない。** 必ず1枚の「いちばん手前に見える面だけの奥行きマップ」に統合してから描画する。
4. **花柄やタイルなど、見分けやすい繰り返し模様を既定にしない。** 模様自体が短い周期を持つと、目が本来の視差とは別の位置で偽融合（false fusion）を起こしやすい。粒状の細かいランダム模様を基本とする。

## 必須の6条件（Thimbleby, Inglis & Witten 1994 準拠）

| 項目 | 推奨設定 | 理由 |
| --- | --- | --- |
| 奥行きマップ | 単一の最近面マップ（白=手前、黒=奥） | 重なった物体の前後関係と遮蔽を破綻させない |
| 対応点の配置 | 左右対称（`left = x - s // 2`, `right = left + s`） | 中心位置の横ずれを防ぐ |
| 遮蔽処理 | 両眼の可視判定（手前の面が左右それぞれの画素を占有） | 重なり境界での二重像・ゴーストを抑える |
| 水平超解像 | 4倍（`--supersample 4`）で計算し縮小 | 1 px 単位の段差や先端のずれを減らす |
| 周期と視差 | 平行法: 周期 `90 px`、最大視差 `14 px` 前後 | 目の負担を抑えつつ、奥行きを明瞭に出す |
| ガイド点と模様 | 上部余白に周期 `P` 間隔の2点＋細かい粒状模様 | 融合しやすくし、偽融合を防ぐ |

## 実行手順

### 1. 環境確認

```bash
python3 -c "import numpy, PIL; print('ok')"
```

不足している場合は `pip install -r requirements.txt` を実行する。

### 2. 奥行きマップ（グレースケールPNG）を用意する

- 推奨サイズ: `1100 x 610`（左右余白と上ガイド点を含めると `1140 x 680`）。
- 値の意味: 黒 (`0`) が背景、白 (`255`) がいちばん手前。
- **左右端の安全余白**: 左右 `90 px` 以上は背景 (`0`) にしておくと、端の欠けや折り返しを防げる。
- **立体の丸み**: 物体ごとに単調な平面（ベタ塗り）ではなく、距離変換や断面プロファイルで中央に向かってなだらかな丸みを付けると立体感が出る。
- **複数物体の重なり**: 奥の物体から手前の物体の順に1枚の奥行きマップへ上書きする（例: 奥 30%、中 60%、手前 90%）。

### 3. ステレオグラムを生成する

既定の富士山デモで動作確認する場合:

```bash
python3 scripts/generate_stereogram.py \
  --preset fuji \
  --palette indigo \
  --out output/fuji-stereo.png \
  --save-depth output/fuji-depth.png \
  --save-art output/fuji-art.png
```

自作の奥行きマップから生成する場合:

```bash
python3 scripts/generate_stereogram.py \
  --depth output/my-depth.png \
  --period 90 \
  --max-disparity 14 \
  --supersample 4 \
  --palette gold \
  --mode parallel \
  --out output/my-stereo.png
```

- 交差法（cross-eye）にしたい場合は `--mode cross` を指定する。
- 利用可能な配色: `gold`, `indigo`, `forest`, `coral`, `mono`。

### 4. 独立復元器で検証する（必須）

生成スクリプトとは別のロジック（対称中点 SAD 照合）で完成 PNG を読み戻し、ずれと再現率を確認する。

```bash
python3 scripts/verify_stereogram.py \
  --image output/my-stereo.png \
  --depth output/my-depth.png \
  --period 90 \
  --max-disparity 14 \
  --out-decoded output/my-decoded.png \
  --sanity-check
```

確認する合格目安:
- `sanity_check.detected_dx_px` が `12.0` 前後（±2 px 以内）であること（復元器の向きと単位の検証）。
- `alignment.dx_px` が `0` 近傍（目安 ±2 px 以内）、`corr` が高いこと（目安 0.85 以上）。
- `my-decoded.png` を目視し、輪郭の二重化や欠けがないこと。

### 5. ユーザーへの提示

以下の3点を並べて提示する。
1. 完成したステレオグラム PNG（見方: 平行法なら上部2つの点が3つに見え、中央の点が重なる位置で焦点を合わせる）
2. 答え合わせ用の原画または奥行きマップ PNG
3. 独立復元画像と検証数値（`dx_px`, `dy_px`, `corr`, `fg_within_2px_pct`）

## 参考文献

- Thimbleby HW, Inglis S, Witten IH. Displaying 3D images: algorithms for single-image random-dot stereograms. *Computer*. 1994;27(10):38-48. https://doi.org/10.1109/2.318576
