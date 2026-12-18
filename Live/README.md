# マシュマロ 死体　配信スタジオ v9

このページは旧Blender版の説明です。現在の起動先は、プロジェクト直下の「マシュマロ配信.app」と「配信スタジオ.command」です。操作は [新しい配信アプリの説明](../Studio/README.md) を参照してください。

旧版を使う場合はプロジェクト直下で次を実行します。Blenderの3Dビュー左上に「カメラ開始」と「表情」が出ます。

```zsh
/Applications/Blender.app/Contents/MacOS/Blender -b model/マシュマロ死体_配信用_v9.blend --python-exit-code 1 -P Live/studio.py
```

## フロントカメラで動かす

1. 「カメラ開始」を押します。macOSからカメラの許可を求められたら、使用する場合のみ許可してください。
2. 顔と左右の肩を画面に収め、目を開けて口を閉じ、正面を向きます。最初に検出した18フレームで基準を作ります。「顔 ＋ 肩」と出たら、ゆっくり首を振ってください。
3. 椅子の位置を変えた後は「正面を再設定」を使います。「顔のみ」の間は肩の追従が弱まります。顔が途切れると動きが徐々に中立へ戻ります。
4. 「停止」でカメラを解放し、元のサンプル動作へ戻します。造形を編集して保存するときも先に停止してください。

カメラを変える場合は停止して、3Dビューで N キーを押し「配信」を開きます。カメラ番号は初期値 0、水平画角は仮に65度です。正確な画角が分かる場合は合わせてください。複数のカメラを接続しているときは番号が異なる場合があります。カメラが開かない場合は、ほかのカメラアプリを閉じ、macOSの「システム設定」→「プライバシーとセキュリティ」→「カメラ」で起動元の許可を確認してください。

MediaPipe Face LandmarkerとPose Landmarker Liteを使います。入力画像は最大幅640ピクセルに抑え、顔は最大24回/秒、肩は最大6回/秒で推定します。Blenderのライブ更新は最大24回/秒です。

## 表情と体

「自然」は自動追従です。「うれしい」「ウインク」「怒り」「悲しみ」「びっくり」「いたずら」「楽しい」を重ねられます。表情を選んだままでも、発話時には口の形をカメラ入力へ寄せます。母音は唇の開き、丸み、横幅から近似しています。音声は使いません。

胸、首、頭の回転を分け、両肩の傾きとひねりを胸に配分します。視線、左右のまぶたと眉、口角も追従します。腕と指は手動のボーン操作です。ライブ時は髪、平紐、フードに減衰ばねを使い、体の動きに少し遅れて揺れてから静止します。通常再生では平紐とフードに92フレームのクロスキャッシュを使います。

「配信」に出る相対距離は正面を設定した距離を1とした推定値です。顔の25点を標準形状に合わせ、肩幅と肩の奥行きの変化を併用します。実寸の距離や周囲の部屋の形は測れません。手で顔を隠す、極端に横を向く、照明が暗いなどの条件で不安定になります。カメラの画像はこのMac内の処理にだけ使います。ファイルへの記録やネットワーク送信はしません。

## Blenderで編集する

v9の普段の顔は上まぶたを下げ、眉を少し上げています。白シャツは身頃、台襟、左右の折り襟で構成し、その上に首の後ろまで回るフードを重ねています。服を照合するにはカメラ「照合｜白シャツとフード」と画像「したい｜服の重ね合わせ 45%」を使います。

v7では頬と顎の奥行き、唇の厚み、首筋を調整しています。「フード｜重ねた布と裏地」は上端とハトメを固定し、肩は頂点ウェイトで支えています。非表示の「クロス｜フードの内側」の変位をジオメトリノードで転送します。「クロス｜フードの基準」は静止時の計算に必要です。配信中はこの転送を停止し、横揺れと背面のたわみをシェイプキーで動かします。フードと身体の衝突判定はありません。

v5では細い毛束と浮き毛を各毛束に沿って配置しました。アウトライナーで「細い毛束と浮き毛」を検索すると個別に編集できます。表情とカメラの Blush 入力は肌に影響しません。

v4で「上半身｜肩と首」に新しい「頭部｜原画0201」を重ね、同じリグに接続しました。髪の長さと揺れは「Hair controls」の Length と Sway で調整できます。雫は48フレーム周期です。改訂原画に合わせて胸は G 一文字にし、マシュマロを3個にしました。

「model/マシュマロ死体_配信用_v9.blend」を直接開くと、配信用の追加UIなしで編集できます。ポーズモードで「Face controls」のカスタムプロパティを使います。手動で表情を作る場合は先に動作サンプルのアクションを外します。口の開きは Jaw Open または A I U E O M の合計を1以内に、各目の Blink と Squint の合計も1以内にすると破綻を抑えられます。目、眉、胸のプリントはパック済みのRGBA画像を差し替えられます。

v6の「したい.png」は両目の傾きと顔の中心線を補正し、頭頂と顎先を基準に位置をそろえています。カメラ「照合｜したい・正面」を選んでシーンカメラに設定し、オーバーレイとエンプティ表示を有効にして「したい｜歪み補正・正面ガイド 45%」の目のアイコンをオンにすると重ねられます。ガイドはレンダーに映りません。

旧原画の照合は「原画照合｜左下の正面・正投影」をシーンカメラにして、表示オーバーレイとエンプティの表示を有効にし、「原画の透かし」コレクション内の「改訂原画｜IMG_0201・正面に重ねる」を表示します。表示の初期値はオフです。頭頂と顎の高さを基準に重ねています。画像自体はレンダーに入りません。

## 実装と検証

Blender 5.0.1、Apple Silicon、Python 3.11。Live/.venv に依存環境を導入済みです。削除した場合のみ次回の起動時に pip で再取得します。Live/build/build_live.py は元モデルから v3 を作るソースです。v4 の再生成には保存済みの v3 を使います。次のコマンドは手動編集を引き継がないため、出力には別のファイル名を指定してください。通常起動では実行しません。

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b model/マシュマロ死体_配信用_v3.blend --python-exit-code 1 -P Live/build/head_v4.py -- "$PWD/model/再生成_v4.blend"
```

v5 は保存済みの v4 から次のように作成します。

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b model/マシュマロ死体_配信用_v4.blend --python-exit-code 1 -P Live/build/refine_v5.py -- "$PWD/model/再生成_v5.blend"
```

v6は保存済みのv5と Live/build 内の補正ガイド、座標データを使います。補正データを再計算する場合のみ Node.js と Playwright で `node Live/build/register_shitai.cjs` を実行します。

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b model/マシュマロ死体_配信用_v5.blend --python-exit-code 1 -P Live/build/align_v6.py -- "$PWD/model/再生成_v6.blend"
```

v7は保存済みのv6から生成します。フードと平紐のキャッシュも再計算します。

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b model/マシュマロ死体_配信用_v6.blend --python-exit-code 1 -P Live/build/sculpt_v7.py -- "$PWD/model/再生成_v7.blend"
```

検証用のコマンドはプロジェクトのルートで実行します。テストはカメラを開きません。

```sh
Live/.venv/bin/python Live/test_tracking.py
/Applications/Blender.app/Contents/MacOS/Blender -b model/マシュマロ死体_配信用_v9.blend --python-exit-code 1 -P Live/test_studio.py
```

前者は既知の3D座標を投影して回転と相対移動を照合します。後者はMatplotlib同梱のテスト写真から顔と肩を検出し、別プロセスからの受信、リグの回転、表情、停止時の復帰を確認します。実カメラでの遅延や精度を測る試験は含みません。

### 使用データ

- [MediaPipe Face Landmarker](https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task)
- [MediaPipe Pose Landmarker Lite](https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task)
- [MediaPipe canonical face model](https://github.com/google-ai-edge/mediapipe/blob/master/mediapipe/modules/face_geometry/data/canonical_face_model.obj)

各ファイルのハッシュは models.sha256 にあります。
