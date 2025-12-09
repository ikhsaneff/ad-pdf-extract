import json
from typing import List
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parents[1]))

from models.ad_models import ADRule, Aircraft, EvaluationResult, ModelApplicability

class ADEvaluator:
    def __init__(self):
        self.rules: List[ADRule] = []
    
    def load_all_ad_files_from_path(self, directory: Path) -> None:
        #load all AD JSON files
        if not directory.exists():
            print(f"[ERROR] Directory {directory} does not exist")
            return
        
        json_files = list(directory.glob("*.json"))
        
        if not json_files:
            print(f"[ERROR] No JSON files found in {directory}")
            return
        
        for json_file in json_files:
            try:
                with open(json_file, 'r') as f:
                    data = json.load(f)
                
                if 'ad' in data:
                    ad_rule = ADRule(**data['ad'])
                    self.rules.append(ad_rule)
                    print(f"[INFO] Loaded {ad_rule.ad_id} from {json_file.name}")
                else:
                    print(f"[WARNING] Skipped {json_file.name} - unknown format")
                    
            except Exception as e:
                print(f"[ERROR] Error loading {json_file.name}: {e}")
    
    def evaluate(self, aircraft: Aircraft, ad_id: str) -> EvaluationResult:
        #sanity check. find the rule
        ad_rule = self._find_ad_rule(ad_id)
        if not ad_rule:
            return EvaluationResult(
                aircraft=aircraft,
                ad_id=ad_id,
                is_applicable=False,
                reason=f"AD {ad_id} not found in rule database"
            )
        
        #quick check. is model even in this AD?
        if aircraft.model not in ad_rule.model_set:
            return EvaluationResult(
                aircraft=aircraft,
                ad_id=ad_id,
                is_applicable=False,
                reason=f"Model {aircraft.model} not covered by this AD",
                matched_model=None
            )
        
        #find specific model applicability rule
        model_rule = self._find_model_rule(ad_rule, aircraft.model)
        
        #check variant constraints
        if not self._check_variant_constraint(aircraft, model_rule):
            variant_str = f" variant {aircraft.variant}" if aircraft.variant else ""
            required_variants = ", ".join(model_rule.variants) if model_rule.variants else "none specified"
            return EvaluationResult(
                aircraft=aircraft,
                ad_id=ad_id,
                is_applicable=False,
                reason=f"Model {aircraft.model}{variant_str} not covered - only variants [{required_variants}] are applicable",
                matched_model=aircraft.model
            )
        
        #check MSN constraints
        if not self._check_msn_constraint(aircraft, model_rule):
            return EvaluationResult(
                aircraft=aircraft,
                ad_id=ad_id,
                is_applicable=False,
                reason=f"MSN {aircraft.msn} excluded by MSN constraints",
                matched_model=aircraft.model
            )
        
        #check modification constraints (exclusions)
        exclusion_result = self._check_modification_exclusions(aircraft, model_rule)
        if exclusion_result:
            return EvaluationResult(
                aircraft=aircraft,
                ad_id=ad_id,
                is_applicable=False,
                reason=exclusion_result,
                matched_model=aircraft.model
            )
        
        #if passed all checks. aircraft is applicable
        variant_str = f" ({aircraft.variant})" if aircraft.variant else ""
        return EvaluationResult(
            aircraft=aircraft,
            ad_id=ad_id,
            is_applicable=True,
            reason=f"Model {aircraft.model}{variant_str} with MSN {aircraft.msn} is affected by this AD",
            matched_model=aircraft.model
        )
    
    def evaluate_all(self, aircraft: Aircraft) -> List[EvaluationResult]:
        #evaluate aircraft against all rules
        return [self.evaluate(aircraft, ad.ad_id) for ad in self.rules]
    
    def _find_ad_rule(self, ad_id: str) -> ADRule:
        for rule in self.rules:
            if rule.ad_id == ad_id:
                return rule
        return None
    
    def _find_model_rule(self, ad_rule: ADRule, model: str) -> ModelApplicability:
        #find specific model applicability rule
        for model_rule in ad_rule.applicable_models:
            if model_rule.model == model:
                return model_rule
        return None
    
    def _check_variant_constraint(self, aircraft: Aircraft, model_rule: ModelApplicability) -> bool:
        #check if aircraft variant meets constraints.
        #returns True if aircraft variant is included, False if excluded.
        
        # If no variants are specified in the AD rule, all variants are applicable
        if not model_rule.variants:
            return True
        
        # If AD rule has specific variants, check if aircraft variant matches
        # If aircraft has no variant specified, it doesn't match
        if not aircraft.variant:
            return False
        
        # Check if aircraft variant is in the allowed list
        return aircraft.variant in model_rule.variants
    
    def _check_msn_constraint(self, aircraft: Aircraft, model_rule: ModelApplicability) -> bool:
        #check if aircraft MSN meets constraints.
        #returns True if aircraft is included, False if excluded.
        
        if not model_rule.msn_constraint:
            return True  #no constraint. all MSNs are included
        
        constraint = model_rule.msn_constraint
        
        #if all_msns is True and no specific exclusions, include
        if constraint.all_msns:
            #check if MSN is in any exclusion list
            if constraint.specific_msns and aircraft.msn in constraint.specific_msns:
                return False  #excluded by specific MSN list
            
            if constraint.msn_ranges:
                for start, end in constraint.msn_ranges:
                    if start <= aircraft.msn <= end:
                        return False  #excluded by range
            
            return True  #not excluded, so included
        
        #if all_msns is False, check if MSN is specifically included
        if constraint.specific_msns and aircraft.msn in constraint.specific_msns:
            return True
        
        if constraint.msn_ranges:
            for start, end in constraint.msn_ranges:
                if start <= aircraft.msn <= end:
                    return True
        
        return False  #not in inclusion list
    
    def _check_modification_exclusions(self, aircraft: Aircraft, model_rule: ModelApplicability) -> str:
        #check if aircraft has any modifications that exclude it from the AD.
        #returns exclusion reason string if excluded, None if not excluded.
        
        for mod_constraint in model_rule.modification_constraints:
            if not mod_constraint.excludes:
                continue  #only care about exclusions

            #check if aircraft has this modification
            if aircraft.has_modification(
                mod_constraint.modification_id, 
                mod_constraint.revision
            ):
                revision_str = f" {mod_constraint.revision}" if mod_constraint.revision else ""
                return (
                    f"Excluded by {mod_constraint.modification_id}{revision_str} "
                    f"applied in {mod_constraint.applied_in}"
                )
        
        return None