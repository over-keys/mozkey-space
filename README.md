# mozkey-space

[本家 Mozkey v1.2.0](https://github.com/koyasi777/mozkey/tree/v1.2.0) を起点に、**Space キーで変換する入力スタイル**に合わせたフォークです。

## 本家との違い

- **Space 変換に Zenz 補正。** ライブ変換を使わなくても、Space を押したときに通常の Mozc 変換に加えてローカルの Zenz が文脈に合わせて補正します。キーの割り当ては変更不要です。
- **補正待ちでも Enter は一度で確定。** Space 変換の補正待ちに Enter を押した場合、待機期限までに採用できる Zenz の結果が届けばそれを、届かなければ通常の Mozc の結果を確定します（1.2.1 以降）。
- **日付をそのまま入力。** 日本語入力中も、数字の直後の中黒は半角スラッシュになります（例：`12・10` → `12/10`）。数字の直後以外では中黒のままです。
- **初期設定は Space 変換向け。** Zenz 補正はオン、Space 変換での補正開始遅延は 0 ms。ライブ／リアルタイム変換と、句読点による自動変換・直接確定はオフです。更新しても、保存済みの設定は上書きしません。

## Mitsume 検証ブランチ

「入力補助」で **Mitsume** と **Zenz 補正**を個別に設定できます。
Mitsume は初期設定でオフです。オンにすると初回の Space 変換で Mozc
候補を並べ替え、Zenz もオンならその結果を Zenz が補正します。
Mitsume だけ試す場合は Zenz をオフにしてください。
Mitsume Nano・Medium と従来の Zenz 3.2 を同梱した検証用インストーラーは、
[GitHub Actions](https://github.com/over-keys/mozkey-space/actions/workflows/mitsume-installers.yml) の成功した実行からダウンロードできます。
対象は Windows x64（未署名 MSI）と Apple Silicon Mac（未公証 PKG）です。正式リリースではありません。
Mitsume をオンにすると「入力補助」で Nano と Medium を選べます。Windows x64 の Medium は軽量化した Q8 版です。
[本家の設計資料](docs/design_doc/mitsume_unified_ranking.md)

## ダウンロード

[mozkey-space の Releases](https://github.com/over-keys/mozkey-space/releases/latest) の Assets から、Windows x64／ARM64 用の `.msi` または macOS Universal（Apple Silicon／Intel）用の `.pkg` を選んでください。Windows 版は未署名、macOS 版は未署名・未公証です。配布元と `SHA256SUMS.txt` をご確認ください。

共通機能やインストール手順は、[本家 Mozkey の README](https://github.com/koyasi777/mozkey/blob/v1.2.0/README.md) を参照してください。**ダウンロード先は上の mozkey-space Releases です。**

本家とは同じ環境で併用できず、インストールすると置き換わります。本家のバイナリ設定ファイルは直接流用しないでください。旧 mozkey-space 5.x から移行する場合は、設定・辞書をバックアップしたうえで旧版をアンインストールしてください。

[ライセンス](LICENSE) · [第三者ソフトウェア・データのライセンス](THIRD_PARTY_NOTICES.md)
