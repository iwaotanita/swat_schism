# convert_jma_to_swat.py
# 目的: 気象庁(JMA)からダウンロードした気象データ(CSV, Shift-JIS)を
#       SWAT+の入力形式(txt)に変換するスクリプト
#
# 前提:
# 1. 気象庁の「過去の気象データダウンロード」サイトからデータを取得
#    - 地点: 石垣島, 伊原間, 盛山 (3地点)
#    - 項目: 日別値 (降水量, 平均気温, 最高気温, 最低気温, 日照時間, 平均風速, 相対湿度)
#    - 期間: 2018/1/1 〜 2025/12/31
#    - ファイル形式: CSV
#
# 2. ダウンロードしたファイルを `jma_weather.csv` という名前で保存
#
# 実行方法:
# python convert_jma_to_swat.py

import pandas as pd
import os

def convert_jma(input_file='jma_weather.csv', output_prefix='weather_'):
    print(f"Loading {input_file}...")
    
    # JMA CSVはヘッダーが複雑（数行ある）でShift-JIS。
    # 通常、データ開始行は5-6行目あたり。ヘッダーをスキップして読む。
    try:
        df = pd.read_csv(input_file, encoding='shift_jis', header=None)
    except FileNotFoundError:
        print(f"Error: {input_file} not found. Please download JMA data first.")
        return

    # データ開始行を探す（日付列がある行）
    start_row = 0
    for i, row in df.iterrows():
        # 日付フォーマット YYYY/M/D を探す
        if str(row[0]).count('/') == 2:
            start_row = i
            break
    
    # ヘッダーを付けて再読み込み
    df = pd.read_csv(input_file, encoding='shift_jis', header=start_row-1)
    
    # 列名の整理（マルチヘッダー対応が必要だが、簡易的に列位置で処理）
    # 日付列、降水量列、気温列などを特定する必要がある。
    # ここでは、一般的なJMA形式を想定して列インデックスで処理する。
    # 注意: ダウンロード時の項目選択順序によって列が変わるので、必ず確認が必要。
    
    # ユーザーへの案内:
    print("
--- Column Mapping Check ---")
    print("Please verify the column indices based on your CSV structure:")
    for i, col in enumerate(df.columns):
        print(f"{i}: {col}")
    print("----------------------------
")

    # 日付列の処理
    # 通常、0列目が日付
    df['Date'] = pd.to_datetime(df.iloc[:, 0])
    
    # 出力用データフレーム作成
    # SWAT+形式: YYYYMMDD, pcp(mm), tmp_max(C), tmp_min(C), solar(MJ/m2), wind(m/s), hmd(fraction)
    
    out_df = pd.DataFrame()
    out_df['Date'] = df['Date'].dt.strftime('%Y%m%d')
    
    # 降水量 (Precipitation) - 列インデックスを仮定（通常1列目あたり）
    # ※ ユーザー環境に合わせて修正が必要な箇所
    out_df['pcp'] = df.iloc[:, 1]  # 降水量の合計(mm)
    
    # 気温 (Temperature)
    out_df['tmp_mean'] = df.iloc[:, 4] # 平均気温(℃)
    out_df['tmp_max'] = df.iloc[:, 7]  # 最高気温(℃)
    out_df['tmp_min'] = df.iloc[:, 10] # 最低気温(℃)

    # 日照時間から日射量への簡易換算 (あるいは日射量データがあればそれを使う)
    # ここでは日照時間(h)を仮定
    out_df['solar'] = df.iloc[:, 13] * 0.5 # 簡易係数 (要調整)
    
    # 風速
    out_df['wind'] = df.iloc[:, 16] # 平均風速(m/s)

    # 相対湿度
    out_df['hmd'] = df.iloc[:, 19] / 100.0 # 平均蒸気圧(hPa)などから計算が必要な場合もあるが、湿度が直接あると仮定

    # 欠測値処理 (-99.0 for SWAT)
    out_df = out_df.fillna(-99.0)

    # ファイル書き出し (カンマ区切り、ヘッダーなし)
    output_file = f"{output_prefix}swat.txt"
    # SWAT+ format: Header line with start date? No, simple daily values usually specific to the station file.
    # But for QSWAT+, we often prepare individual files per variable or a combined one.
    # Let's output a combined CSV for easy import.
    
    out_df.to_csv(output_file, index=False)
    print(f"Converted data saved to {output_file}")
    print("NOTE: Please check the column mapping in the script if values look wrong.")

if __name__ == "__main__":
    convert_jma()
