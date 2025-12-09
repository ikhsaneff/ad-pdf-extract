import sys
from pathlib import Path
import pdfplumber
import yaml
import json
from datetime import datetime

#insert parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))
from utils.extractor import ADExtractor
from models.ad_models import ADRule

def save_rule(rule: ADRule, output_path: str):
    output = {
        "ad": rule.model_dump(),
        "metadata": {
            "extraction_method": "LLM extraction using GPT 4o mini with Pydantic validation",
            "ad_id": rule.ad_id,
            "total_models": len(rule.applicable_models),
            "timestamp": datetime.now().strftime("%Y%m%d_%H%M%S")
        }
    }

    with open(output_path, 'w') as f:
        json.dump(output, f, indent=2)

    print(f"[INFO] Saved {rule.ad_id} to: {Path(output_path).name}")
    return output_path

def main():
    #load config
    with open("config.yaml", "r") as f:
        config = yaml.safe_load(f)
    
    #initialize extractor
    extractor = ADExtractor(api_key=config["OPENAI_API_KEY"], openai_model="gpt-4o-mini")
    
    input_dir = Path(__file__).parent.parent / "input" / "ad_docs"
    
    #load and extract ADs from PDFs
    ad_documents = []
    for pdf_path in input_dir.glob("*.pdf"):
        text = ""

        with pdfplumber.open(str(pdf_path)) as pdf:
            for page in pdf.pages:
                text += page.extract_text() or ""

        ad_documents.append({
            'text': text,
            'name': pdf_path.stem
        })
    
    #extract ad rules from parsed pdfs
    extracted_rules = extractor.extract_multiple(ad_documents)
    
    output_dir = Path(__file__).parent.parent / "output" / "ad_data"
    output_dir.mkdir(exist_ok=True)
    
    #save extracted rules to JSON files
    saved_files = []
    for rule in extracted_rules:
        filename = rule.ad_id.replace("/", "-").replace("\\", "-") + ".json"
        output_path = output_dir / filename
        save_rule(rule, str(output_path))
        saved_files.append(str(output_path))
    
    print(f"\n[INFO] Saved {len(saved_files)} AD files to: {output_dir}")
    for file in saved_files:
        print(f"- {Path(file).name}")
                
    return extracted_rules

if __name__ == "__main__":
    main()