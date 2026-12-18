"""
Daily Weather + Top News Email Reporter
Designed for GitHub Actions (no interactive console prompts).

Required environment variables:
    WEATHER_LATITUDE
    WEATHER_LONGITUDE
    WEATHER_LOCATION
    EMAIL_TO
    GMAIL_ADDRESS
    GMAIL_APP_PASSWORD

Optional:
    TIME_ZONE (default: Asia/Kolkata)
"""

import time
import html
import logging
import os
import smtplib
import xml.etree.ElementTree as ET

from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from urllib.parse import quote
from zoneinfo import ZoneInfo

import requests
from dotenv import load_dotenv

load_dotenv()


# ---------------------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------------------

APP_NAME = "Daily Weather and News Briefing"

TIME_ZONE = os.getenv("TIME_ZONE", "Asia/Kolkata")

WEATHER_API = "https://api.open-meteo.com/v1/forecast"

LATITUDE = float(os.getenv("WEATHER_LATITUDE", "11.0168"))
LONGITUDE = float(os.getenv("WEATHER_LONGITUDE", "76.9558"))

LOCATION_NAME = os.getenv(
    "WEATHER_LOCATION",
    "Coimbatore, Tamil Nadu, India"
)

EMAIL_TO = os.getenv("EMAIL_TO")
GMAIL_ADDRESS = os.getenv("GMAIL_ADDRESS")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")

REQUEST_TIMEOUT = 25
NEWS_ITEMS_PER_CATEGORY = 2

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------
# COMMON HELPERS
# ---------------------------------------------------------------------

def local_now():
    return datetime.now(ZoneInfo(TIME_ZONE))


def safe_value(value, unit=""):
    return "N/A" if value is None else f"{value}{unit}"


def weather_description(code):

    descriptions = {
        0: "Clear sky",
        1: "Mainly clear",
        2: "Partly cloudy",
        3: "Overcast",
        45: "Fog",
        48: "Depositing rime fog",
        51: "Light drizzle",
        53: "Moderate drizzle",
        55: "Dense drizzle",
        61: "Slight rain",
        63: "Moderate rain",
        65: "Heavy rain",
        71: "Slight snow",
        73: "Moderate snow",
        75: "Heavy snow",
        80: "Rain showers",
        81: "Moderate rain showers",
        82: "Violent rain showers",
        95: "Thunderstorm",
        96: "Thunderstorm with hail",
        99: "Severe thunderstorm",
    }

    return descriptions.get(code, "Unknown weather")


# ---------------------------------------------------------------------
# WEATHER
# ---------------------------------------------------------------------

def get_weather():

    params = {
        "latitude": LATITUDE,
        "longitude": LONGITUDE,

        "current": [
            "temperature_2m",
            "relative_humidity_2m",
            "apparent_temperature",
            "precipitation",
            "weather_code",
            "wind_speed_10m",
            "wind_gusts_10m",
            "cloud_cover",
            "surface_pressure",
        ],

        "hourly": [
            "temperature_2m",
            "precipitation_probability",
            "weather_code",
            "wind_speed_10m",
        ],

        "daily": [
            "temperature_2m_max",
            "temperature_2m_min",
            "precipitation_probability_max",
            "precipitation_sum",
            "weather_code",
            "sunrise",
            "sunset",
            "uv_index_max",
            "wind_speed_10m_max",
        ],

        "timezone": TIME_ZONE,
        "forecast_days": 1,
        "forecast_hours": 12,
    }

    response = requests.get(
        WEATHER_API,
        params=params,
        timeout=REQUEST_TIMEOUT,
    )

    response.raise_for_status()

    return response.json()


def build_weather_report(data):

    current = data["current"]
    daily = data["daily"]

    current_report = {
        "condition": weather_description(
            current.get("weather_code")
        ),
        "temperature": safe_value(
            current.get("temperature_2m"), " °C"
        ),
        "feels_like": safe_value(
            current.get("apparent_temperature"), " °C"
        ),
        "humidity": safe_value(
            current.get("relative_humidity_2m"), "%"
        ),
        "rain": safe_value(
            current.get("precipitation"), " mm"
        ),
        "wind": safe_value(
            current.get("wind_speed_10m"), " km/h"
        ),
        "wind_gusts": safe_value(
            current.get("wind_gusts_10m"), " km/h"
        ),
        "cloud_cover": safe_value(
            current.get("cloud_cover"), "%"
        ),
        "pressure": safe_value(
            current.get("surface_pressure"), " hPa"
        ),
    }

    today = {
        "condition": weather_description(
            daily["weather_code"][0]
        ),
        "high": safe_value(
            daily["temperature_2m_max"][0], " °C"
        ),
        "low": safe_value(
            daily["temperature_2m_min"][0], " °C"
        ),
        "rain_chance": safe_value(
            daily["precipitation_probability_max"][0], "%"
        ),
        "rainfall": safe_value(
            daily["precipitation_sum"][0], " mm"
        ),
        "uv_index": safe_value(
            daily["uv_index_max"][0]
        ),
        "max_wind": safe_value(
            daily["wind_speed_10m_max"][0], " km/h"
        ),
        "sunrise": daily["sunrise"][0].split("T")[-1],
        "sunset": daily["sunset"][0].split("T")[-1],
    }

    hourly_rows = []

    hourly = data.get("hourly", {})

    for index, time_value in enumerate(hourly.get("time", [])):

        def hourly_value(key):
            values = hourly.get(key, [])
            return values[index] if index < len(values) else None

        hourly_rows.append({
            "time": datetime.fromisoformat(
                time_value
            ).strftime("%I:%M %p"),

            "condition": weather_description(
                hourly_value("weather_code")
            ),

            "temperature": safe_value(
                hourly_value("temperature_2m"), " °C"
            ),

            "rain_chance": safe_value(
                hourly_value("precipitation_probability"), "%"
            ),

            "wind": safe_value(
                hourly_value("wind_speed_10m"), " km/h"
            ),
        })

    return {
        "location": LOCATION_NAME,
        "generated_at": local_now().strftime(
            "%d %b %Y, %I:%M %p"
        ),
        "current": current_report,
        "today": today,
        "hourly": hourly_rows,
    }


# ---------------------------------------------------------------------
# INTERNATIONAL + INDIAN NEWS
# Google News RSS - No API key required
# ---------------------------------------------------------------------

def fetch_news(query, category):

    rss_url = (
        "https://news.google.com/rss/search?q="
        f"{quote(query)}&hl=en-IN&gl=IN&ceid=IN:en"
    )

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"
        )
    }

    response = None
    success = False

    for attempt in range(3):

        try:

            response = requests.get(
                rss_url,
                headers=headers,
                timeout=REQUEST_TIMEOUT,
            )

            if response.status_code == 429:

                wait_time = 10 * (attempt + 1)

                logger.warning(
                    "Google News rate limit reached. "
                    "Retrying in %s seconds...",
                    wait_time,
                )

                if attempt < 2:
                    time.sleep(wait_time)

                continue

            response.raise_for_status()

            success = True
            break

        except requests.RequestException as error:

            logger.warning(
                "News request failed for %s: %s",
                category,
                error,
            )

            if attempt < 2:
                time.sleep(5 * (attempt + 1))

    if not success or response is None:

        logger.error(
            "Unable to fetch %s after retries.",
            category,
        )

        return []

    try:

        root = ET.fromstring(response.content)

    except ET.ParseError as error:

        logger.error(
            "Unable to parse %s RSS feed: %s",
            category,
            error,
        )

        return []

    items = []

    for item in root.findall("./channel/item"):

        title = item.findtext(
            "title",
            default=""
        ).strip()

        link = item.findtext(
            "link",
            default=""
        ).strip()

        published = item.findtext(
            "pubDate",
            default=""
        ).strip()

        source_node = item.find("source")

        source = (
            source_node.text.strip()
            if source_node is not None and source_node.text
            else "News source"
        )

        if title and link:

            items.append({
                "category": category,
                "title": title,
                "source": source,
                "published": published,
                "link": link,
            })

        if len(items) >= NEWS_ITEMS_PER_CATEGORY:
            break

    return items


def get_top_news():

    international = fetch_news(
        "world international news when:1d",
        "International News",
    )

    indian = fetch_news(
        "India national news when:1d",
        "Indian News",
    )

    return {
        "international": international,
        "india": indian,
    }


# ---------------------------------------------------------------------
# EMAIL CONTENT
# ---------------------------------------------------------------------

def create_plain_text(weather, news):

    current = weather["current"]
    today = weather["today"]

    lines = [
        f"DAILY WEATHER & NEWS BRIEFING - {weather['location']}",
        f"Generated: {weather['generated_at']}",

        "",

        "WEATHER NOW",
        f"Condition: {current['condition']}",
        f"Temperature: {current['temperature']}",
        f"Feels like: {current['feels_like']}",
        f"Humidity: {current['humidity']}",
        f"Rain: {current['rain']}",
        f"Wind: {current['wind']}",
        f"Wind gusts: {current['wind_gusts']}",
        f"Cloud cover: {current['cloud_cover']}",
        f"Pressure: {current['pressure']}",

        "",

        "TODAY'S FORECAST",
        f"Condition: {today['condition']}",
        f"High / Low: {today['high']} / {today['low']}",
        f"Rain chance: {today['rain_chance']}",
        f"Expected rainfall: {today['rainfall']}",
        f"UV index: {today['uv_index']}",
        f"Maximum wind: {today['max_wind']}",
        f"Sunrise: {today['sunrise']}",
        f"Sunset: {today['sunset']}",

        "",

        "NEXT 12 HOURS",
    ]

    for row in weather["hourly"]:

        lines.append(
            f"{row['time']} | {row['condition']} | "
            f"{row['temperature']} | Rain: {row['rain_chance']} | "
            f"Wind: {row['wind']}"
        )

    for key in ("international", "india"):

        lines.extend([
            "",
            "TOP " + key.upper() + " NEWS",
        ])

        if not news[key]:
            lines.append("No news items were available.")

        for index, item in enumerate(news[key], start=1):

            lines.extend([
                f"{index}. {item['title']}",
                f"   Source: {item['source']} | "
                f"Published: {item['published']}",
                f"   Read: {item['link']}",
            ])

    lines.extend([
        "",
        "Weather data: Open-Meteo",
        "News headlines: Google News RSS",
    ])

    return "\n".join(lines)


def create_html_email(weather, news):

    current = weather["current"]
    today = weather["today"]

    def esc(value):
        return html.escape(str(value))

    current_items = [
        ("Condition", current["condition"]),
        ("Temperature", current["temperature"]),
        ("Feels like", current["feels_like"]),
        ("Humidity", current["humidity"]),
        ("Rain", current["rain"]),
        ("Wind", current["wind"]),
        ("Wind gusts", current["wind_gusts"]),
        ("Cloud cover", current["cloud_cover"]),
        ("Pressure", current["pressure"]),
    ]

    cards = "".join(
        f"""
        <tr>
            <td style="padding:10px;border:1px solid #e8edf2;width:33%">
                <div style="font-size:12px;color:#687386">
                    {esc(label)}
                </div>
                <strong style="font-size:16px;color:#172033">
                    {esc(value)}
                </strong>
            </td>
        </tr>
        """
        for label, value in current_items
    )

    forecast_items = [
        ("Condition", today["condition"]),
        ("High / Low", f"{today['high']} / {today['low']}"),
        ("Rain chance", today["rain_chance"]),
        ("Expected rainfall", today["rainfall"]),
        ("UV index", today["uv_index"]),
        ("Maximum wind", today["max_wind"]),
        ("Sunrise", today["sunrise"]),
        ("Sunset", today["sunset"]),
    ]

    forecast_html = "".join(
        f"""
        <tr>
            <td style="padding:8px;border-bottom:1px solid #eee">
                {esc(key)}
            </td>
            <td style="padding:8px;border-bottom:1px solid #eee">
                <b>{esc(value)}</b>
            </td>
        </tr>
        """
        for key, value in forecast_items
    )

    hourly_html = "".join(
        "<tr>"
        f"<td>{esc(row['time'])}</td>"
        f"<td>{esc(row['condition'])}</td>"
        f"<td>{esc(row['temperature'])}</td>"
        f"<td>{esc(row['rain_chance'])}</td>"
        f"<td>{esc(row['wind'])}</td>"
        "</tr>"
        for row in weather["hourly"]
    )

    def news_section(key, heading):

        items = news[key]

        if not items:

            return (
                f"<h2>{heading}</h2>"
                "<p>No news items were available.</p>"
            )

        blocks = []

        for index, item in enumerate(items, start=1):

            blocks.append(
                f"""
                <div style="padding:12px 0;border-bottom:1px solid #e8edf2">
                    <b>
                        {index}.
                        <a href="{esc(item['link'])}" style="color:#075985">
                            {esc(item['title'])}
                        </a>
                    </b>

                    <div style="font-size:12px;color:#64748b;margin-top:5px">
                        {esc(item['source'])} |
                        {esc(item['published'])}
                    </div>
                </div>
                """
            )

        return f"<h2>{heading}</h2>{''.join(blocks)}"

    return f"""
    <!doctype html>

    <html>

    <body style="
        margin:0;
        padding:22px;
        background:#f2f5f8;
        font-family:Arial,sans-serif;
        color:#172033;
    ">

    <div style="
        max-width:720px;
        margin:auto;
        background:white;
        border:1px solid #e5eaf0;
        border-radius:12px;
        overflow:hidden;
    ">

        <div style="
            background:#123b5d;
            padding:24px;
            color:white;
        ">

            <div style="font-size:12px;letter-spacing:1px">
                DAILY BRIEFING
            </div>

            <h1 style="margin:8px 0">
                Weather & News
            </h1>

            <div>
                {esc(weather['location'])}
            </div>

            <div style="
                font-size:12px;
                margin-top:8px;
                color:#d4e0e9;
            ">
                {esc(weather['generated_at'])}
            </div>

        </div>

        <div style="padding:22px">

            <h2>Current Weather</h2>

            <table style="width:100%;border-collapse:collapse">
                {cards}
            </table>

            <h2 style="margin-top:25px">
                Today's Forecast
            </h2>

            <table style="width:100%;border-collapse:collapse">
                {forecast_html}
            </table>

            <h2 style="margin-top:25px">
                Next 12 Hours
            </h2>

            <div style="overflow-x:auto">

                <table style="
                    width:100%;
                    font-size:12px;
                    text-align:left;
                    border-collapse:collapse;
                ">

                    <tr style="background:#eaf0f5">
                        <th>Time</th>
                        <th>Condition</th>
                        <th>Temp</th>
                        <th>Rain %</th>
                        <th>Wind</th>
                    </tr>

                    {hourly_html}

                </table>

            </div>

            {news_section('international', 'Top 2 International News')}

            {news_section('india', 'Top 2 Indian News')}

            <div style="
                margin-top:24px;
                padding-top:12px;
                border-top:1px solid #e8edf2;
                color:#7b8794;
                font-size:11px;
            ">

                Weather: Open-Meteo |
                Headlines: Google News RSS

                <br>

                Automatically generated.
                Headlines link to their original publisher pages.

            </div>

        </div>

    </div>

    </body>
    </html>
    """


# ---------------------------------------------------------------------
# SEND EMAIL
# ---------------------------------------------------------------------

def send_email(weather, news):

    required = {
        "EMAIL_TO": EMAIL_TO,
        "GMAIL_ADDRESS": GMAIL_ADDRESS,
        "GMAIL_APP_PASSWORD": GMAIL_APP_PASSWORD,
    }

    missing = [
        name
        for name, value in required.items()
        if not value
    ]

    if missing:

        raise RuntimeError(
            "Missing environment variables: "
            + ", ".join(missing)
        )

    message = MIMEMultipart("alternative")

    message["Subject"] = (
        f"Daily Weather & News | {LOCATION_NAME} | "
        f"{local_now().strftime('%d %b %Y')}"
    )

    message["From"] = GMAIL_ADDRESS
    message["To"] = EMAIL_TO

    message.attach(
        MIMEText(
            create_plain_text(weather, news),
            "plain",
            "utf-8",
        )
    )

    message.attach(
        MIMEText(
            create_html_email(weather, news),
            "html",
            "utf-8",
        )
    )

    with smtplib.SMTP_SSL(
        "smtp.gmail.com",
        465,
        timeout=30,
    ) as server:

        server.login(
            GMAIL_ADDRESS,
            GMAIL_APP_PASSWORD,
        )

        server.sendmail(
            GMAIL_ADDRESS,
            [EMAIL_TO],
            message.as_string(),
        )

    logger.info(
        "Briefing email sent to %s",
        EMAIL_TO,
    )


# ---------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------

def main():

    logger.info(
        "Starting %s",
        APP_NAME,
    )

    logger.info(
        "Location: %s",
        LOCATION_NAME,
    )

    weather_data = get_weather()

    weather_report = build_weather_report(
        weather_data
    )

    logger.info(
        "Weather data collected."
    )

    news = get_top_news()

    logger.info(
        "Collected %d international and %d Indian headlines.",
        len(news["international"]),
        len(news["india"]),
    )

    send_email(
        weather_report,
        news,
    )

    logger.info(
        "Daily briefing completed successfully."
    )


if __name__ == "__main__":
    main()
