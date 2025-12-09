import json
from typing import List
from pydantic import ValidationError
from openai import OpenAI
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from models.ad_models import ADRule # type: ignore

class ADExtractor:
    def __init__(self, api_key: str, openai_model: str = "gpt-4o-mini"):
        self.openai_model = openai_model
        self.client = OpenAI(api_key=api_key)

    def extract_with_validation(self, ad_text: str, ad_name: str) -> ADRule:
        print(f"\n[INFO] Extracting {ad_name}")

        #call openai api to extract ad rule in structured format
        extracted_dict = self._call_openai_api(ad_text)

        print("[INFO] Validating with Pydantic schema...")
        try:
            #validate extracted dict against ADRule schema
            validated_rule = ADRule(**extracted_dict)
            print(f"[INFO] {validated_rule.ad_id} validation successful!")

            return validated_rule

        except ValidationError as e:
            print(f"[ERROR] Validation failed. Errors: {e}")
            raise

    def _call_openai_api(self, ad_text: str) -> dict:
        schema = ADRule.model_json_schema()

        prompt = (
            "Extract structured Airworthiness Directive (AD) rules from this regulatory document. "
            "Return ONLY JSON that conforms to the provided schema.\n\n"
            "AD Text:\n"
            f"{ad_text}\n\n"
            "Extraction rules:\n"
            "1. List ALL aircraft models in applicability\n"
            "2. \"except those on which [mod] embodied\" → excludes: true\n"
            "3. Production mods → applied_in: \"production\"\n"
            "4. Service bulletins → applied_in: \"service\"\n"
            "5. Extract revision numbers (e.g., \"Rev 04\")\n"
            "6. \"all MSN\" → all_msns: true\n"
            "7. VARIANTS: When you see a model like 'DC-10-30F (KC-10A and KDC-10)', extract:\n"
            "   - model: 'DC-10-30F'\n"
            "   - variants: ['KC-10A', 'KDC-10']\n"
            "   If no variants are specified in parentheses, set variants to null\n\n"
        )

        try:
            response = self.client.chat.completions.create(
                model=self.openai_model,
                messages=[{"role": "user", "content": prompt}],
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": "ad_rule",
                        "schema": schema,
                        "strict": True
                    }
                },
                max_tokens=2000,
                temperature=0
            )
            
            content = response.choices[0].message.content

            if isinstance(content, str):
                return json.loads(content)
            else:
                return content
        except Exception as e:
            raise RuntimeError(f"[ERROR] OpenAI API request failed: {e}")

    def extract_multiple(self, ad_documents: List[dict]) -> List[ADRule]:
        rules = []

        #iterate through parsed pdfs and extract ad rules
        for doc in ad_documents:
            try:
                rule = self.extract_with_validation(doc['text'], doc['name'])
                rules.append(rule)
            except Exception as e:
                print(f"[ERROR] Failed: {e}")
                continue
        return rules