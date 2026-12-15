# Forecasting model (XGBoost)

- `XGBOOST_REGRESSOR.ipynb`: training notebook (Abhijeet Singh).
- `xgb_forecast_ahead3.json`: the model used by the controller. Input: the last 6 windows (10 minutes each); output: traffic 3 windows ahead.
- `xgb_forecast_ahead4.json`: 4 windows ahead, tried in Run 4 and not kept.

Data: per-minute request counts from the NASA-HTTP logs, grouped into 10-minute windows. Trained on July 1995, tested on August 1995.

Features (16, all from the 6 input windows, see `Code/Actuator/s2_decide.py`): the 6 values, mean, standard deviation, min, max, a weighted recent average, three differences, the trend slope and last/mean.

Because the replay sends 5.5x the real traffic, the controller divides by 5.5 before predicting and multiplies the answer back.

Quick check (should print 2201):

```powershell
cd Code
python -c "from Actuator.s2_decide import forecast; print(forecast([1650,1760,1925,2200,2310,2640], 3))"
```
