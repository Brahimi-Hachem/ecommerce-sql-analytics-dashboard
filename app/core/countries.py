"""Explicit country name to ISO 3166-1 alpha-3 mapping for the choropleth.

Names not listed here are not mapped and are shown with their revenue on the Countries page.
Not mapped on purpose: "European Community" and "Unspecified" are not countries; "Channel
Islands" and "West Indies" are regions covering several territories.
"""

from __future__ import annotations

ISO3 = {
    "Australia": "AUS",
    "Austria": "AUT",
    "Bahrain": "BHR",
    "Belgium": "BEL",
    "Bermuda": "BMU",
    "Brazil": "BRA",
    "Canada": "CAN",
    "Cyprus": "CYP",
    "Czech Republic": "CZE",
    "Denmark": "DNK",
    "EIRE": "IRL",
    "Finland": "FIN",
    "France": "FRA",
    "Germany": "DEU",
    "Greece": "GRC",
    "Hong Kong": "HKG",
    "Iceland": "ISL",
    "Israel": "ISR",
    "Italy": "ITA",
    "Japan": "JPN",
    "Korea": "KOR",
    "Lebanon": "LBN",
    "Lithuania": "LTU",
    "Malta": "MLT",
    "Netherlands": "NLD",
    "Nigeria": "NGA",
    "Norway": "NOR",
    "Poland": "POL",
    "Portugal": "PRT",
    "RSA": "ZAF",
    "Saudi Arabia": "SAU",
    "Singapore": "SGP",
    "Spain": "ESP",
    "Sweden": "SWE",
    "Switzerland": "CHE",
    "Thailand": "THA",
    "USA": "USA",
    "United Arab Emirates": "ARE",
    "United Kingdom": "GBR",
}

UK_NAME = "United Kingdom"
UK_ISO3 = "GBR"


def to_iso3(name: str) -> str | None:
    return ISO3.get(name)
