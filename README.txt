# requirements.txt
requests>=2.31.0

# setup.py
from setuptools import setup, find_packages

setup(
    name="fpl-email-generator",
    version="1.0.0",
    description="Generate HTML email templates for FPL mini league summaries",
    packages=find_packages(),
    install_requires=[
        "requests>=2.31.0",
    ],
    python_requires=">=3.7",
)

# README.md
# FPL Mini League Email Generator

This Python script generates beautiful HTML email templates with comprehensive Fantasy Premier League (FPL) mini league summaries.

## Features

- **Gameweek Summary**: Top scorers, most transferred players, and general FPL statistics
- **Mini League Performance**: Manager rankings and points for the current gameweek  
- **Ownership Analysis**: Compare your mini league's player ownership vs global percentages with color-coded differences
- **Professional HTML Email Template**: Mobile-responsive design with FPL branding

## Setup Instructions

1. **Install Python** (3.7 or higher) if you don't have it already
2. **Download the files** to a folder on your Windows system
3. **Open Command Prompt** or PowerShell in the folder
4. **Install dependencies**:
   ```
   pip install requests
   ```

## How to Run

1. **Open PyCharm** and open the project folder
2. **Run the main script**: `fpl_email_generator.py`
3. **Enter your Mini League ID** when prompted
   - You can find this in your FPL mini league URL: `https://fantasy.premierleague.com/leagues/{YOUR_ID}/standings/c`
4. **Wait for processing** (may take a few minutes for large leagues)
5. **HTML file will be generated** in the same folder

## Finding Your Mini League ID

1. Go to your FPL mini league page
2. Look at the URL: `https://fantasy.premierleague.com/leagues/XXXXXX/standings/c`
3. The number `XXXXXX` is your Mini League ID

## What the Report Includes

### Gameweek Summary
- Top 10 point scorers for the current gameweek
- 5 most transferred in players globally
- 5 most transferred out players globally
- Mini league manager performance rankings

### Ownership Analysis (Top 30 Most Owned in Your League)
- Player name, team, and position
- Ownership percentage in your mini league
- Global ownership percentage  
- Difference between the two (color-coded: green for higher than global, red for lower)

## Output

The script generates an HTML file named: `fpl_gw{gameweek}_summary_{timestamp}.html`

You can:
- Open it in any web browser to view
- Use it as an email template
- Send it directly via email clients that support HTML

## Free to Run

This script is completely free to use and only requires:
- Python (free)
- Internet connection to access FPL API (free)
- No API keys or paid services required

## Rate Limiting

The script includes built-in delays to respect the FPL API rate limits and avoid being blocked.

## Troubleshooting

- **"Failed to get data" error**: Check your internet connection and mini league ID
- **Script runs slowly**: This is normal for large leagues as it needs to fetch each manager's data
- **Missing ownership data**: Some managers may have their teams set to private

Enjoy your automated FPL reports! 🏆⚽