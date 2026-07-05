#!/usr/bin/env python3
"""
Shared transaction categorization for the personal finance pipeline.

All pipeline stages import from here so keyword changes are made in one place.
"""
import re


def normalize_desc(desc: str) -> str:
    """
    Normalize a transaction description for robust keyword matching and dedup.

    Strips punctuation/special chars, collapses whitespace, lowercases.
    e.g. "TIMHORTONS#21040CALGARY"       → "timhortons 21040calgary"
    e.g. "TELUS MOBILITY PREAUTH EDMONTON" → "telus mobility preauth edmonton"
    e.g. "PAYMENT-THANKYOU"               → "payment thankyou"
    """
    s = str(desc).lower()
    s = re.sub(r'[^a-z0-9 ]', ' ', s)   # non-alphanumeric → space
    s = re.sub(r'\s+', ' ', s).strip()  # collapse runs of spaces
    return s


# ── Transfer keyword list (all in normalized form) ────────────────────────────
# These are checked first, before any income/expense logic.

_TRANSFER_KEYWORDS = [
    # Credit card payments — both sides of the transfer
    'payment thank you',    # CC statement: "PAYMENT - THANK YOU"
    'payment thankyou',     # CC statement PDF: "PAYMENT-THANKYOU"
    'credit card payment',  # Chequing debit: "CREDIT CARD PAYMENT"
    'creditcardpayment',    # Chequing debit PDF variant
    # TD inter-account transfers — spaced and no-space (PDF) variants
    'tfr to',   # "TFR-TO XXXXXXXX"
    'tfr fr',   # "TFR-FR XXXXXXXX"
    'tfrto',    # "TFRTOXXXXXXXX" (PDF extraction)
    'tfrfr',    # "TFRFRXXXXXXXX" (PDF extraction)
    # Electronic fund transfers
    'e tfr',            # "E-TFR ***WpnEPAY"
    'send e tfr',       # "SENDE-TFR***"
    'sende tfr',        # PDF variant of above
    'interac e transfer',
    'e transfer',
    # PC Mastercard payments (PC Financial money account)
    'pymt money account',
    'pymtmoneyaccount',
    # TD LOC minimum payment + insurance (automatic debit from chequing)
    'pyt ins',
    'pyt+ins',
    # TD points / automatic savings transfers (spaced and no-space variants)
    'pts to',
    'ptsto',    # PDF no-space variant "PTSTO: XXXXXXX"
    'pts frm',
    'pts from',
    # Generic online banking keywords
    'ebank',
    'online banking',
    'online transfer',
    # Wealthsimple Canada investment transfers (appear as "WF/CA...")
    'wf ca',
    'wsinvestments',     # Wealthsimple investment purchase from chequing
    # TD savings-to-savings transfer codes
    'ssvto',             # "SSVTO: 89286289257"
    'ssv to',            # "SSV TO: 89286289257" (space variant)
    'ssv frm',           # "SSV FRM: 89286245896" (space variant)
    # TD "EMS FROM savings" transfers between accounts
    'emsfr',             # "EMSFR:8928-6289257" savings→chequing
]


def categorize_transaction(row) -> str:
    """
    Map a ledger row to a personal-finance taxonomy category.

    Normalization is applied internally so this works on both raw CSV/PDF
    descriptions and any pre-processed forms.
    """
    desc         = normalize_desc(str(row.get('description', '')))
    amount       = float(row['amount'])
    account_type = str(row.get('account_type', ''))

    # ── Internal transfers (net-zero; excluded from P&L) ──────────────────
    if any(kw in desc for kw in _TRANSFER_KEYWORDS):
        return 'Transfer_Internal'
    # Also catch arbitrary TD "XxxxxxTFR-TO/FR" patterns (e.g. "uj244tfrfr4018412")
    if re.search(r'tfr(to|fr|from)', desc):
        return 'Transfer_Internal'

    # ── Inflows (positive amounts) ─────────────────────────────────────────
    if amount > 0:
        # Employment income — match employer name OR payroll keywords
        if any(k in desc for k in [
            'payroll', 'salary', 'globaltechgroup pay',
            'communications pay',   # prior employer (Communications)
            'deltec pay', 'deltec ap',  # Deltec employer payroll
            'wavepyrl pay', 'wave pyrl',  # WavePYRL payroll platform
        ]):
            return 'Revenue_Salary'
        # Government benefits / EI
        if any(k in desc for k in ['empl ins', 'emplins', 'employment insurance']):
            return 'Revenue_Other_Income'
        # Loan / line-of-credit draws — financing inflow, not operating income
        if any(k in desc for k in [
            'consumer ln', 'ln proceed', 'loan proceed', 'consumerlnproceed',
        ]):
            return 'Revenue_Loan_Proceeds'
        # Tax refunds / government credits
        if any(k in desc for k in [
            'refund', 'tax refund', 'gst', 'hst',
            'canwrksben', 'can wrks ben',   # Canada Workers Benefit
            'cdacarbonrebate', 'cda carbon',  # Canada Carbon Rebate
            'fedclimateinc', 'fed climate',   # Federal Climate Action Incentive
            'federalpymt', 'federal pymt',    # Federal government payment (tax refund / CERB / etc)
        ]):
            return 'Revenue_Refunds'
        # Post-secondary student aid
        if any(k in desc for k in ['student aid', 'ab student aid']):
            return 'Revenue_Education_Funding'
        # Employer / consulting income not caught above
        if 'globaltechgroup' in desc:
            return 'Revenue_Other_Income'
        # Savings interest
        if 'interest credit' in desc:
            return 'Revenue_Interest_Income'
        return 'Revenue_Other'

    # ── Outflows (negative amounts) ────────────────────────────────────────

    # Mortgage / loan repayments
    if account_type in ('mortgage', 'loan'):
        return 'Expense_Liability_Repayment'
    if any(k in desc for k in [
        'mortgage', 'td mortgage', 'loan payment', 'ln pymt', 'lnpymt',
        'debit memo', 'debitmemo',   # bank-initiated debt payoff (e.g. LOC closure, car loan rollover)
    ]):
        return 'Expense_Liability_Repayment'

    # Phone — explicit carrier names only (avoids false matches on 'mobile')
    if any(k in desc for k in [
        'telus mobility', 'telusmobility',
        'telus pre auth', 'teluspre auth', 'telus pre-auth',
        'telus communications', 'telus comm',
        'teluscommunications',   # no-space PDF variant "TELUSCOMMUNICATIONSW"
        'bell mobility', 'rogers wireless', 'fido', 'koodo',
    ]):
        return 'Expense_Utilities_Phone'

    # Coffee shops
    if any(k in desc for k in ['timhortons', 'tim hortons', 'starbucks', 'second cup']):
        return 'Expense_Food_Coffee'

    # Groceries
    if any(k in desc for k in [
        'grocery', 'supermarket', 'safeway', 'sobeys', 'loblaws',
        'no frills', 'real canadian', 'costco', 'superstore',
        'rcss',           # Real Canadian Superstore (PC Mastercard abbrev.)
        'pc express',     # PC Express grocery pickup
        'pcexpress',
        'real cdn',       # Real Canadian Superstore alternate abbrev.
        'save on foods',  # Save-On-Foods chain
        'saveonfoods',    # no-space variant
        'co op food', 'co-op food',
        '7 eleven', '7eleven',       # 7-Eleven convenience store
        'realcanadian', 'real canadian',  # Real Canadian Superstore (no-space PDF form)
        'joy slucky', 'joyslucky',   # Joy's Lucky 7 Food Store
        'macs conv', 'macsconv',     # Mac's Convenience Store chain
    ]):
        return 'Expense_Food_Groceries'

    # Dining / delivery
    if any(k in desc for k in [
        'restaurant', 'dinner', 'lunch',
        'a w ', 'a wstore', 'a&w',  # A&W (normalized "a w " or "a wstore")
        'mcdonald', 'mcdonalds',    # McDonald's (any form)
        'dairy queen', 'dairyqueen', 'dq grill', 'dqgrill',
        'subway',                   # Subway sandwich chain
        'wendy', 'wendys',
        'carl s jr', 'carlsjr', 'carls jr', 'carl sjr',
        'jollibee',
        'popeyes',
        'chartwells',               # campus food services
        'leopold',                  # Leopold's Tavern
        'colombian',                # The Colombian café
        'pact on whyte', 'pactonwhyte',
        'spirit leaf', 'spiritleaf',
        'doordash', 'dashpass', 'ubereats', 'skip the dishes',
        'pizza', 'donair', 'burger', 'burgers',
        'sushi', 'japanese cuisine', 'pho', 'ramen',
        'five guys', 'fiveguys',
        'odd company', 'woodshed',
        'smoking barrel', 'smokingbarrel',  # Two Smoking Barrels
        'twosmokingbarrels',
        'blanco cantina', 'blancocantina',
        'nick s steakhouse', 'nicksteakhouse',
        'blowers and grafton', 'blowersandgrafton',
        'moxies',
        'buckingham', 'thebuckingham',
        'mike s famous', 'mikesfamous',
        'primetime',                # Primetime Donair
        'sakana',                   # Sakana Japanese Cuisine
        'liquor', 'lcbo', 'beer store',  # liquor stores → dining-adjacent
        'mktbeermarket', 'beer market',
        'odd company',
        'the mash', 'themash',
        'blakbar', 'blak bar',
        'laurels on whyte',
        'cook county', 'cookcounty',
        'beirut shawarma', 'beirutshawarma',
        'thai bistro', 'thaibistro',
        'daawat', 'great indian', 'greatindian',
        'tesoro italian', 'tesoroitalian',
        'remedy cafe',      # Remedy café (canonical form — bare 'remedy' added below)
        'route 99', 'route99',
        'the sandwich project',
        'steel wheels', 'steelwheels',
        'denny', 'dennys',
        'iyycburg',
        'edojapon', 'edo japan',
        'sandwich bar', 'nhon hoa', 'nhonhoa',
        'taco', 'tacos',
        'hudsons',         # Hudsons bar/restaurant
        'fattoushe', 'fattoush',
        'goose 500', 'goose500',
        'pals sandwich', 'palssandwich',
        'backstreet pub', 'backstreetpub',
        'caspian kebab', 'caspiankebab',
        'caboose', 'district cafe', 'districtcafe',
        'the next act', 'thenextact',
        'observatory', 'observatoryinc',
        'marlotacos', 'marlos tacos',
        'o byrne', 'obyrne',
        'blak bar', 'blakbar',
        'ghost by medium', 'ghostbymedium',
        'daou 96', 'dayou 96',       # Asian restaurant
        'yelod ice cream', 'yelodicecream', 'yelo ',  # Yelo? Dice Cream + variants
        'white rabbit ice', 'whiterabbitic',
        'd spot dessert', 'dspot',
        'oakberry', 'acai',
        'dorinku', 'tokyo',
        'maki maki', 'makimaki',
        'block 1912', 'block1912',
        'firehousesubs', 'firehouse subs',
        'tiki tiki', 'tikitiki',
        'good buddy', 'goodbuddy',
        'lotus house', 'lotushouse',
        'mr mrs singh', 'mrsingh',
        'old szechuan', 'oldszechuan',
        'via cibo', 'viacibo',
        'penny coffee', 'pennycoffee',
        'shengs tea', 'shengstea',
        'muttart',         # Muttart Conservatory café
        'ukrainian house', 'ukrainianhouse',
        'streats', 'streat',
        'canteen', 'cafeteria',
        'black dog', 'blackdog',     # Black Dog Freehouse pub
        'brook s nf', 'brooksnf', 'brook snf',  # Brook's Natural Foods deli
        'edojapan',                 # Edo Japan (alt spelling)
        'mike sfamous',             # Mike's Famous (no apostrophe-space form)
        'h2o lounge', 'h2olounge',  # H2O Lounge
        'junque cellar', 'junquecellar',  # Junque Cellar
        'brewhou',                  # Canadian Brewhouse
        'remedy',                   # Remedy Café
        'oddcompany', 'odd company',  # Odd Company (TST-OddCompany-xxx form)
        'thesandwichproject',       # The Sandwich Project (no-space PDF form)
        'cheeselouise', 'cheeslouise',  # Cheese Louise restaurant
        'petersdrivein',            # Peter's Drive-In (Calgary)
        'laurel sonwhyte', 'laurelsonwhyte',  # Laurel's on Whyte (apostrophe stripped)
        'barburrito',               # Bar Burrito Mexican restaurant
        'mlsnack', 'ml snack',      # MLS Snack House
        'hashbreakfast', 'hash breakfast',  # Hash Breakfast Eatery
        'lsfoodie', 'ls foodie',    # LS Foodie Bistro (UofA)
        'pipfood', 'pip food',      # PIP Food & Drink
        'grillyz',                  # Grillyz
        'blenzon',                  # Blenzon (juice bar / café)
        'chicken house', 'chickenhouse',  # Chicken House Catering / restaurant
        'sylvanstar',               # Sylvan Star Cheese (food market)
        'divyasutra',               # Divyasutra Plaza food vendor
        'cocacola',                 # Coca-Cola vending machines
        'vending',                  # generic vending machine
        'canacabana', 'canna cabana',  # Canna Cabana cannabis retail
        'cannacabana',              # Canna Cabana (no-space PDF form)
        'budbar',                   # Bud Bar cannabis retail
        'mktbeermarket', 'beer market',
    ]):
        return 'Expense_Food_Dining'

    # Retail shopping
    if any(k in desc for k in [
        'amazon', 'amzn',            # Amazon (full name and abbreviation)
        'best buy', 'bestbuy', 'walmart', 'wal mart', 'wal martsupercenter',
        'ikea', 'home depot', 'homedepot',
        'canadian tire', 'canadiantire', 'www canadiantire',
        'sport chek',
        'shoppers', 'sdm',           # Shoppers Drug Mart (SDM2418, SDM XXXX)
        'pharmacy',                  # standalone pharmacies
        'google ',                   # Google Play / subscriptions (space avoids "googlemail" etc.)
        'apple com', 'microsoft',
        'kms tools', 'kmstools',     # tool & hardware retailer (spaced + no-space)
        'ls track', 'lstrackntrail', # outdoor gear
        'ls warrior',                # LS Warrior Supplements
        'nait bookstore', 'bookstore',
        'princess auto', 'princessauto',  # hardware/auto parts
        'marks ', "mark's", 'mark s', 'marks store',  # Mark's Work Wearhouse
        'acoustic music',            # music store
        'hairdress', 'barber', 'handsome',  # grooming
        'tommy gun', 'tommygun',     # Tommy Gun's barber
        'ifix', 'phone repair', 'tech repair',
        'stubhub',                   # ticket marketplace
        'modbody',                   # Mod Body / lingerie
        'staples',                   # office supply
        'london drugs', 'londondrugs',
        'canpouches',                # nicotine pouches
        'uptopp', 'uptop shopping',  # online shopping
        'lp uptop', 'lp*uptop',
        'blushlane', 'blush lane',   # natural beauty
        'yesmeen', 'hairstyling',
        'pet valu', 'petvalu',
        'pawn princess', 'pawnprincess',
        'bulk barn', 'bulkbarn',
        'sport chek', 'sportchek',
        'thistle and spire', 'thistleandspire',  # lingerie/clothing brand
        'skims',                                  # clothing brand
        'svcbnkitshop', '1 svc bn kit',          # military canteen kit shop
        'concept2',                              # rowing machine / fitness equipment
        'customer care', 'customercare',         # subscription/service (CUSTOMERCARE.CO)
        'cannabis', 'dispensary',    # cannabis retail
        'cannab',                    # cannabis (end of descriptor: "TWENTYFOURKARATSCANNAB")
        'dank',                      # Dank cannabis store
        'twenty four karats', 'twentyfourkarats',  # Twenty Four Karats Cannabis
        'kingsway mal', 'kingswaymal',   # Kingsway Mall
        'acoustic music', 'acousticmusicshop',  # Acoustic Music Shop
        'telussouthgate', 'telus southgate',    # Telus retail store (Southgate)
        'onlyfans',                  # OnlyFans subscription
        'spdrae', 'spd rae',         # SPD Rae Collection (clothing)
        'lsthepaintspot', 'the paint spot', 'paintspot',  # The Paint Spot (art supplies)
        'beryls bloomers', 'berylsbloomers',  # Beryl's Bloomers (flower shop / gift)
        'canalta',                   # Canalta Hotels (travel accommodation)
        'sandman',                   # Sandman Hotel
    ]):
        return 'Expense_Discretionary_Shopping'

    # Groceries — add convenience stores and health food stores
    if any(k in desc for k in [
        'convenience', 'natural foods', 'naturalfoods',
        'co-op food', 'coopfood',
    ]):
        return 'Expense_Food_Groceries'

    # Service fees / subscriptions
    if any(k in desc for k in [
        'movat fee', 'movat',        # Movat athletic/service fee
        'service charge', 'bank fee', 'nsf', 'monthly fee',
        'ludus', 'martial arts',     # gym / martial arts membership
        'clbjj',                     # Calgary/Edmonton BJJ gym
        'wolfhouse mma', 'wolfhousemma',
        'fitness', ' gym ', 'golds gym', 'gold s gym', 'goldsgym',
        'abc 30134',   # ABC Fitness (Gold's Gym billing descriptor)
        'badlands training', 'badlandstraining',
        'spotify', 'netflix', 'disney', 'apple one',  # streaming subscriptions
        'amazon prime', 'youtube',
        'roku for', 'rokoufor',      # Roku streaming subscriptions
        'stream amg', 'streamamg',   # AMG streaming
        'purchase interest charge',  # PC Mastercard interest label
        'paymytuition', 'pay my tuition',  # tuition payment service
        'annual fee',
        'alumni',           # alumni association membership fee
        'northernalberta',  # NAIT or Northern Alberta professional fee
        'ymca',             # YMCA membership / recreation
        'rokufor',          # Roku streaming subscriptions (no-space form: "RokuforBellMedia")
        'seekhd',           # SeekHD streaming service
        'debitmemo',        # DEBIT MEMO — bank admin fee (loan setup, etc.)
        'debit memo',       # DEBIT MEMO (space variant from OCR/chequing)
        'courtofjustice', 'court of justice',  # court fines / administrative fees
        'canadiancorps', 'canadian corps',  # Canadian Corps of Commissionaires membership
        'badlands music', 'badlandsmusic',  # Badlands Music Festival
        'uoflsports', 'uofl sports',  # U of Lethbridge sports/recreation
        'medhatflc',                  # Medicine Hat Fitness/Leisure Centre
    ]):
        return 'Expense_Fees_Services'
    # Generic fee/charge keywords (lower priority — checked after specific ones)
    if 'fee' in desc or 'charge' in desc:
        return 'Expense_Fees_Services'

    # Interest charges (exclude "interest credit" which is income)
    if 'interest' in desc and 'credit' not in desc:
        return 'Expense_Interest'

    # Rent (LOC/chequing rent payments — "RENTER'S XXXXX" is a rent billing code)
    if re.search(r'\brenter\b', desc):
        return 'Expense_Housing_Rent'

    # Insurance — full word and common abbreviations/carriers
    if any(k in desc for k in [
        'insurance', 'intact ins', 'canada life', 'canadalife',
        'manulife', 'sunlife', 'great west life',
    ]):
        return 'Expense_Insurance'
    # " ins " (abbreviation with surrounding spaces — avoids matching "bins")
    if re.search(r'\bins\b', desc):
        return 'Expense_Insurance'

    # Utilities (hydro, gas, electricity, waste)
    if any(k in desc for k in [
        'hydro', 'electricity', 'epcor', 'enmax', 'atco',
        'waste recycling', 'wasteandrecycling', 'waste and recycling',
    ]):
        return 'Expense_Utilities'

    # Internet
    if any(k in desc for k in ['internet', 'shaw ', 'telus internet', 'rogers internet']):
        return 'Expense_Internet'

    # Fuel / gas stations
    if any(k in desc for k in [
        'petro canada', 'petrocanada', 'esso', 'pioneer', 'husky',
        'gas station', 'gas bar',
        'mobil',          # Mobil / Mobil@ gas stations
        'circle k',       # Circle K convenience/gas
        'centex',         # Centex gas stations
        'fas gas', 'fasgas',
        'cancopetroleum', # Canco Petroleum gas bar
        'shellc', 'shell ',  # Shell gas stations
        'truck stop', 'truckstop',   # highway truck stop fuel
        'co op taylor', 'coop taylor', 'cacooptaylor',  # Co-op gas (Taylor, BC and Red Deer)
    ]):
        return 'Expense_Transport_Fuel'
    # 'fuel' alone matches only when no other category claimed it
    if 'fuel' in desc:
        return 'Expense_Transport_Fuel'

    # Transit / rideshare
    if any(k in desc for k in ['transit', 'uber', 'lyft', 'ets ', 'greater edmonton taxi', 'taxi']):
        return 'Expense_Transport_Public'

    # Car rental
    if any(k in desc for k in ['enterprise', 'hertz', 'budget rent', 'avis']):
        return 'Expense_Transport_Rental'

    # Parking
    if any(k in desc for k in ['parking', 'parkkiosks', 'parkindigo', 'cityofedmtickets']):
        return 'Expense_Transport_Parking'

    # Maintenance / repairs / auto service / condo fees
    if any(k in desc for k in [
        'maintenance', 'repair', 'plumbing', 'hvac',
        'celticgrp', 'celtic grp',   # Celtic Group — monthly condo corporation fees
        'jiffy lube', 'jiffylube', 'oil change', 'canadian tire auto',
        'great canadian oil', 'greatcanadianoil',  # Great Canadian Oil Change
        'speedy apollo',    # Speedy Apollo Auto Service
        'volkswagen', 'lethbridge volkswagen',
        'auto service', 'auto centre', 'car wash', 'carwash',
        'rainbow car wash', 'rainbowcarwash',
        'oakfield service',
        'transcanada truck',
    ]):
        return 'Expense_Maintenance'

    # Property / income tax payments
    if 'property tax' in desc:
        return 'Expense_Tax_Property'
    if 'income tax' in desc or 'canada txd' in desc or 'canadatxd' in desc:
        return 'Expense_Tax_Income'

    return 'Expense_Other'
