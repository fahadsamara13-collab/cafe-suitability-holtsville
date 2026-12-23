# Café Site Suitability — Holtsville, NY

Where should a new café open in Holtsville, New York? A weighted-overlay GIS model built on open OpenStreetMap data.

![Café suitability map](cafe_suitability_holtsville.png)

## Method
- Study area: 5 km around Holtsville, NY (40.81538, -73.04511)
- 123 demand anchors mapped (schools, shops, restaurants, pharmacies, banks, bus stops)
- 4 existing cafés mapped as competition
- Weighted overlay: demand 55% + main-road proximity 30% − existing-café competition 35%

## Results
The western corridor is the strongest opportunity zone.

| Rank | Score | Latitude | Longitude |
|------|-------|----------|-----------|
| 1 | 0.830 | 40.83031 | -73.09140 |
| 2 | 0.693 | 40.81131 | -73.07716 |
| 3 | 0.594 | 40.82895 | -73.08072 |

## Files
- `analyze.py` — analysis script (fetches OpenStreetMap data, builds the suitability surface, renders the map)
- `cafe_suitability_holtsville.png` — result map
- `results.json` — model inputs and top sites

## Next steps
Validate top sites with population, income, traffic counts, and zoning data.

Data: © OpenStreetMap contributors, available under the Open Database License.
