# Price sources

CropTally tracks Tomato, Onion, and Potato in Rajasthan. Market prices are wholesale reference observations in Indian rupees per quintal. A price row records a reporting date, district, market, crop, variety, grade, and three reported prices. An arrival *date* is present in the archive. Arrival *quantity* is absent.

- Directorate of Marketing & Inspection, Department of Agriculture & Farmers Welfare, Government of India. [Variety-wise Daily Market Prices Data of Commodity](https://data.gov.in/resource/variety-wise-daily-market-prices-data-commodity), Open Government Data Platform India. [Government Open Data License – India](https://data.gov.in/Godl).
- Manas Khandelwal. [Daily Market Prices of Commodity India](https://www.kaggle.com/datasets/khandelwalmanas/daily-commodity-prices-india), Kaggle compilation of the preceding government data. The publisher description identifies GODL-India.
- Dhivakar Naidu Sunkari. [India Mandi Daily Commodity Prices](https://huggingface.co/datasets/DHIVAKARNAIDUSUNKARI/mandi-india-daily-prices-2001-2026), yearly transformed Parquet, revision `62ad5b49bc00c60b6303ddf3d74ea0718addb59b`. The publisher credits the Kaggle compilation and the underlying GODL-India data. This project filters the rows to the pilot, normalizes text and currency precision, and applies validity checks documented in the importer.

The 2025 shard contained 6,544 Tomato, 6,192 Onion, and 6,119 Potato rows in Rajasthan before CropTally cleaning. The 2026 shard ends on 20 April 2026 for all three pilot crops. Row coverage varies by market and does not describe the dates when a record first appeared online. The portal and its contributors do not endorse CropTally.

The [current OGD resource](https://data.gov.in/catalog/current-daily-price-various-commodities-various-markets-mandi) requires a registered API key. Historical demo operation uses the pinned archive independently of that feed. The live job requires `OGD_API_KEY`; inspect the retrieved manifest and reporting dates when first enabling it.
