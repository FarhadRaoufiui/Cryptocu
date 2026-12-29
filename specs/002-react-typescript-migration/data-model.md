# Data Model: Frontend boundary and view state

The migration introduces no persisted entities and no analytical domain model. These TypeScript shapes mirror existing JSON contracts.

## Shared
- `ApiError`: `{ error: string }`
- `RequestState<T>`: `idle | loading | success(data: T) | empty | error(message: string)`
- `TabId`: `upside | downside | analysis | portfolio | macro`
- `Candle`: `{ t: number; o: number; h: number; l: number; c: number; v: number }` when exposed by an existing response.

## View inputs
- `ScreenQuery`: symbol/market, timeframe, indicator periods, direction, and other currently supported bounded controls.
- `AnalysisQuery`: symbol and timeframe plus existing analysis controls.
- `PortfolioQuery`: budget and existing portfolio settings.
- `MacroQuery`: existing macro parameters.

## View outputs
Use exact response fields discovered from route implementations and fixture capture. Preserve optionality and numeric/string representations at the API boundary; view models may format values but must not reinterpret signals.

## State invariants
- Only the latest request may commit to a view.
- An error payload is never treated as a successful data payload.
- Empty results remain distinguishable from loading and error.
- Formatting is presentation-only and does not mutate API data.
