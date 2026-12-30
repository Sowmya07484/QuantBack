import pandas as pd


def bars(count=100):
    index = pd.bdate_range("2024-01-01", periods=count)
    close = [100 + i * 0.25 + (i % 7) for i in range(count)]
    return pd.DataFrame({
        "Open": close,
        "High": [v + 2 for v in close],
        "Low": [v - 2 for v in close],
        "Close": close,
        "Volume": [1000] * count,
    }, index=index)
