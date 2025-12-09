import sys
from pathlib import Path
import json
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parents[1]))
from typing import List

from models.ad_models import Aircraft, EvaluationResult
from utils.evaluator import ADEvaluator

def format_evaluation_table(results: List[EvaluationResult], ad_ids: List[str]) -> str:
    #format evaluation results as a text table
    output_lines = []
    
    output_lines.append("\n" + "="*126)
    output_lines.append("Aircraft Airworthiness Directive Applicability Evaluation Results")
    output_lines.append("="*126)
    
    #group results by aircraft
    results_by_aircraft = {}
    for result in results:
        # Include variant in the key if present
        variant_str = f" ({result.aircraft.variant})" if result.aircraft.variant else ""
        key = f"{result.aircraft.model}{variant_str} (MSN: {result.aircraft.msn})"
        if key not in results_by_aircraft:
            results_by_aircraft[key] = {}
        results_by_aircraft[key][result.ad_id] = result
    
    # Build header
    header = f"{'Aircraft':<35} | {'Modifications':<40} | "
    for ad_id in ad_ids:
        header += f"{ad_id:<20} | "
    output_lines.append(header)
    output_lines.append("-" * 126)
    
    # Build each aircraft row
    for aircraft_key, ad_results in results_by_aircraft.items():
        # Get first result to access aircraft info
        first_result = list(ad_results.values())[0]
        mods = ", ".join(first_result.aircraft.modifications) if first_result.aircraft.modifications else "None"
        if len(mods) > 38:
            mods = mods[:35] + "..."
        
        row = f"{aircraft_key:<35} | {mods:<40} | "
        
        for ad_id in ad_ids:
            result = ad_results.get(ad_id)
            status = "YES" if result.is_applicable else "NO"
            row += f"{status:<20} | "
        
        output_lines.append(row)
    
    output_lines.append("="*126)
    output_lines.append("\n")
    
    return "\n".join(output_lines)

def main():
    #some paths
    project_root = Path(__file__).resolve().parents[2]
    input_json_path = project_root / "input" / "test_data" / "test_aircrafts_data.json"
    output_dir = project_root / "output" / "evaluation_result"
    ad_data_dir = project_root / "output" / "ad_data"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    #load test data
    if not input_json_path.exists():
        print(f"\n[ERROR] Test aircraft JSON file not found: {input_json_path}")
        print("Please create the file with test aircraft configurations.")
        return
    
    print(f"\n[INFO] Loading test aircraft from: {input_json_path.name}")
    try:
        with open(input_json_path, 'r') as f:
            data = json.load(f)
        
        test_aircrafts = []
        for aircraft_data in data['test_aircraft']:
            aircraft = Aircraft(**aircraft_data)
            test_aircrafts.append(aircraft)

        print(f"[INFO] Loaded {len(test_aircrafts)} test aircraft configurations")
    except Exception as e:
        print(f"\n[ERROR] Failed to load test aircraft: {e}")
        return

    try:
        evaluator = ADEvaluator()
        evaluator.rules = []
        evaluator.load_all_ad_files_from_path(ad_data_dir)

    except Exception as e:
        print(f"\n[ERROR] Error loading AD rules: {e}")
        return
    
    if not evaluator.rules:
        print(f"\n[ERROR] No AD rules loaded. Please check the {ad_data_dir} directory.")
        return
    
    print(f"\n[INFO] Loaded {len(evaluator.rules)} AD rule(s)")
    for rule in evaluator.rules:
        print(f"- {rule.ad_id}: {rule.title}")
    
    #evaluate all aircraft against rules
    print("\n[INFO] Evaluating aircraft against AD rules...")
    all_results = []
    ad_ids = [ad.ad_id for ad in evaluator.rules]
    
    for aircraft in test_aircrafts:
        results = evaluator.evaluate_all(aircraft)
        all_results.extend(results)
    
    #format results as table
    table_output = format_evaluation_table(all_results, ad_ids)
    
    #save to txt file
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_filename = f"evaluation_result_{timestamp}.txt"
    output_path = output_dir / output_filename
    
    try:
        with open(output_path, 'w') as f:
            f.write(f"Aircraft Airworthiness Directive Applicability Evaluation Report\n")
            f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"\nTest Aircraft Source: {input_json_path}\n")
            f.write(f"AD Rules Source: {ad_data_dir}\n")
            f.write(f"Number of Test Aircraft: {len(test_aircrafts)}\n")
            f.write(f"Number of AD Rules: {len(evaluator.rules)}\n")
            f.write(f"\nAD Rules Evaluated:\n")
            for rule in evaluator.rules:
                f.write(f"- {rule.ad_id}: {rule.title}\n")
            f.write("\n")
            f.write(table_output)

            f.write("\n\n")
            f.write("="*126)
            f.write("\nDetailed Evaluation Results\n")
            f.write("="*126)
            f.write("\n\n")
            
            for result in all_results:
                variant_str = f" ({result.aircraft.variant})" if result.aircraft.variant else ""
                f.write(f"Aircraft: {result.aircraft.model}{variant_str} (MSN: {result.aircraft.msn})\n")
                if result.aircraft.variant:
                    f.write(f"Variant: {result.aircraft.variant}\n")
                f.write(f"Modifications: {', '.join(result.aircraft.modifications) if result.aircraft.modifications else 'None'}\n")
                f.write(f"AD: {result.ad_id}\n")
                f.write(f"Applicable: {'YES' if result.is_applicable else 'NO'}\n")
                f.write(f"Reason: {result.reason}\n")
                if result.matched_model:
                    f.write(f"Matched Model: {result.matched_model}\n")
                f.write("-" * 80)
                f.write("\n\n")
        
        print(f"\n[SUCCESS] Evaluation results saved to:")
        print(f"  {output_path}")
        
    except Exception as e:
        print(f"\n[ERROR] Failed to save results: {e}")

if __name__ == "__main__":
    main()