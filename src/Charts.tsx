import {useLayoutEffect, useRef} from 'react'
import {ChartWidgetGrid} from '@tradecanvas/chart/widget'
import type {DataSeries, TimeFrame} from '@tradecanvas/chart'
import type {Bar} from './types'

const intervals: {minutes: number; timeframe: TimeFrame}[] = [
  {minutes: 1, timeframe: '1m'}, {minutes: 5, timeframe: '5m'},
  {minutes: 20, timeframe: '20m'}, {minutes: 60, timeframe: '1h'},
]

// Input time is the minute close, while TradeCanvas identifies a candle by its opening millisecond.
export function candles(rows: Bar[], minutes: number): DataSeries {
  const result: DataSeries = []
  const anchor = rows[0].time - 60
  for (const bar of rows) {
    const bucket = Math.floor((bar.time - 60 - anchor) / (60 * minutes))
    const time = (anchor + bucket * minutes * 60) * 1000
    const prior = result.at(-1)
    if (prior?.time === time) {
      prior.high = Math.max(prior.high, bar.high)
      prior.low = Math.min(prior.low, bar.low)
      prior.close = bar.close
    } else {
      result.push({...bar, time, volume: 0})
    }
  }
  return result
}

export function ReplayGrid({rows, symbol}: {rows: Bar[]; symbol: string}) {
  const host = useRef<HTMLDivElement>(null)
  const grid = useRef<ChartWidgetGrid | null>(null)
  useLayoutEffect(() => {
    const workspace = new ChartWidgetGrid(host.current!, {
      layout: '2x2', layouts: false, bar: false,
      widget: {symbol, theme: 'dark', trading: false, watchlist: false,
        drawingTools: false, resampleTimeframes: false, statusBar: false},
      cells: intervals.map(({timeframe}) => ({timeframe, timeframes: [timeframe]})),
      sync: {time: true, crosshair: true, interval: false, symbol: true},
    })
    grid.current = workspace
    return () => {grid.current = null; workspace.destroy()}
  }, [symbol])
  useLayoutEffect(() => {
    grid.current?.getWidgets().forEach((widget, index) => {
      widget.setData(candles(rows, intervals[index].minutes))
    })
  }, [rows, symbol])
  return <div ref={host} className="trade-workspace" aria-label="Linked TradeCanvas replay charts"/>
}
