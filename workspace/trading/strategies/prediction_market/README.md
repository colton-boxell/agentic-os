# Polymarket/Kalshi Arbitrage Strategy

## Overview

Cross-venue price discrepancy detector and paper-mode arbitrage simulator for prediction markets. Monitors Polymarket and Kalshi for mispriced equivalent markets, sizes positions using fractional Kelly, and simulates fills with slippage.

## Setup

Install dependencies and configure environment variables. See root project documentation for API key setup.

## Usage

Run the full cycle to fetch markets, detect discrepancies, and update paper positions. Output files go to `data/prediction_market/`.

## Architecture

Modular design with separate concerns: `scanner` fetches data, `discrepancy` identifies opportunities, `execution` simulates fills, and `risk` enforces limits.

## API Keys

Add `KALSHI_API_KEY` and `KALSHI_API_SECRET` to `/opt/data/.env`. Polymarket endpoints are public.

## Running Tests

Execute pytest from the project root to run unit and integration tests with mocked API responses.
