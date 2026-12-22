# Forecasting model (XGBoost)

Predicts how many requests will arrive 3 windows ahead, so the controller can start servers before the traffic comes.

**Author:** Abhijeet Singh ([@SuperCluster05](https://github.com/SuperCluster05)), with Sukhman Singh on the forecasting work. Abhishek Khosla prepared the traffic data and connected the model to the controller.

## Files

- `XGBOOST_REGRESSOR.ipynb`: training notebook (Abhijeet Singh).
- `xgb_forecast_ahead3.json`: the model used by the controller. Input: the last 6 windows (10 minutes each); output: traffic 3 windows ahead.
- `xgb_forecast_ahead4.json`: 4 windows ahead, tried in Run 4 and not kept.

## How it works

1. **Data.** Per-minute request counts from the NASA-HTTP logs, grouped into 10-minute windows. Input rows are never built across a gap in the log.
2. **Split by time.** Trained on July 1995, tested on August 1995, so the model is always scored on days it has not seen.
3. **Features (16).** All come from the 6 input windows (see `Code/Actuator/s2_decide.py`): the 6 values, mean, standard deviation, min, max, a weighted recent average, three differences, the trend slope and last/mean.
4. **Model.** `XGBRegressor` with 250 trees, depth 4, learning rate 0.04 and an absolute-error objective, so a few traffic spikes do not dominate the training.

Because the replay sends 5.5x the real traffic, the controller divides by 5.5 before predicting and multiplies the answer back.

## Results on the August test set

Average error (MAE) in requests per 10-minute window. Lower is better.

| Method | 3 windows ahead | 4 windows ahead |
|---|---|---|
| Straight-line trend (the first version of the controller used this) | 97.90 | 112.42 |
| Last value repeated | 77.57 | 80.88 |
| Average of the last 6 windows | 73.81 | 78.28 |
| **XGBoost** | **71.55** | **75.91** |

At 3 windows ahead XGBoost has 27% lower error than the straight-line trend, 8% lower than repeating the last value and 3% lower than the moving average.

**What this means.** The gain over a moving average is small. The model sees only the last hour of traffic, so it cannot know the time of day or the weekday, and adding those would be the next step. The controller does not rely on the forecast alone: it uses the larger of the forecast and the current need, so a low forecast cannot remove servers that are needed now.

## Quick check

Should print 2201:

```powershell
cd Code
python -c "from Actuator.s2_decide import forecast; print(forecast([1650,1760,1925,2200,2310,2640], 3))"
```
