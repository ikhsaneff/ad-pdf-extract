# Aircraft Airworthiness Directive (AD) Evaluation System

## Overview

This system automates the extraction and evaluation of Aircraft Airworthiness Directives (ADs). It uses LLM-powered extraction to parse PDF documents containing AD regulations, then evaluates aircraft configurations against these rules to determine applicability.

**Key Features:**
- Extracts structured AD data from regulatory PDF documents using GPT-4o-mini
- Validates extracted data using Pydantic schemas
- Evaluates aircraft against AD rules considering:
  - Aircraft model compatibility
  - Manufacturer Serial Number (MSN) constraints
  - Modification exclusions
- Generates detailed evaluation reports

## Prerequisites

- I used Python 3.14 to develop, but 3.10+ should works.
- OpenAI API key
- Install required Python packages:
  ```bash
  pip install -r requirements.txt
  ```

## Setup

1. **Modify configuration file to add your OpenAI API key** (`config.yaml` in project root):
   ```yaml
   OPENAI_API_KEY: "your-api-key-here"
   ```

## How to Run

### Step 1: Extract AD Rules from PDFs

Navigate to the `src` directory and run:

```bash
cd src
python main.py
```

**What it does:**
- Reads all PDF files from `input/ad_docs/`
- Extracts AD rules using GPT-4o-mini
- Validates data with Pydantic schemas
- Saves structured JSON files to `output/ad_data/`

**Output:** JSON files named after AD IDs (e.g., `EASA-2025-0254R1.json`, `FAA-2025-23-53.json`)

### Step 2: Evaluate Aircraft Against AD Rules

```bash
cd src/utils
python test_aircraft.py
```

**What it does:**
- Loads test aircraft from `input/test_data/test_aircrafts_data.json`
- Loads extracted AD rules from `output/ad_data/`
- Evaluates each aircraft against all AD rules
- Generates comprehensive evaluation report

**Output:** Text report in `output/evaluation_result/evaluation_result_YYYYMMDD_HHMMSS.txt`

## Viewing Output

### 1. Extracted AD Data
**Location:** `output/ad_data/*.json`

Each JSON file contains:
- AD identification and metadata
- Applicable aircraft models
- MSN constraints
- Modification constraints

**Example:** `output/ad_data/EASA-2025-0254R1.json`

### 2. Evaluation Reports
**Location:** `output/evaluation_result/evaluation_result_*.txt`

Report includes:
- **Summary table**: Quick view of which ADs apply to which aircraft
- **Detailed results**: Complete reasoning for each evaluation decision

**Report sections:**
1. Header with metadata (timestamp, sources, counts)
2. Applicability matrix (YES/NO for each aircraft-AD combination)
3. Detailed evaluation results with reasoning

## Test Data Format

Test aircraft should be defined in `input/test_data/test_aircrafts_data.json`:

```json
{
  "test_aircraft": [
    {
      "model": "A320-214",
      "msn": 5234,
      "modifications": []
    },
    {
      "model": "A320-232",
      "msn": 6789,
      "modifications": ["mod 24591 (production)"]
    }
  ]
}
```

## Troubleshooting

- **No JSON files found**: Ensure AD PDFs are in `input/ad_docs/`
- **API errors**: Check OpenAI API key in `config.yaml`
- **Validation errors**: Review PDF content quality and extraction results
- **No AD rules loaded**: Run `main.py` first to extract AD data

## System Architecture

```
PDF Documents → LLM Extraction → Pydantic Validation → JSON Storage
                                                            ↓
                                                    AD Rule Database
                                                            ↓
Test Aircraft → Applicability Logic → Evaluation Results → Report
```

## Data Models

### ADRule
Represents an Airworthiness Directive with:
- AD identification (ID, issuing authority, effective date)
- Title and description
- List of applicable aircraft models
- Model-specific constraints

### Aircraft
Represents an aircraft configuration with:
- Model designation
- Manufacturer Serial Number (MSN)
- List of applied modifications

### EvaluationResult
Contains evaluation outcome with:
- Aircraft details
- AD identifier
- Applicability decision (YES/NO)
- Detailed reasoning
- Matched model (if applicable)

## Evaluation Logic

The system evaluates aircraft applicability through a multi-step process:

1. **Model Check**: Verify aircraft model is covered by the AD
2. **MSN Constraint Check**: Validate MSN against ranges and specific exclusions
3. **Modification Check**: Determine if applied modifications exclude the aircraft
4. **Result Generation**: Provide clear reasoning for the decision