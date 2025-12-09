from typing import Optional, List, Literal
from pydantic import BaseModel, Field, PrivateAttr

#constraints check for evaluations

class ModificationConstraint(BaseModel):
    modification_id: str = Field(..., description="Modification identifier (e.g., 'mod 24591', 'SB A320-57-1089')")
    revision: Optional[str] = Field(None, description="Specific revision if applicable (e.g., 'Rev 04')")
    applied_in: Literal["production", "service"] = Field(..., description="Where modification was applied")
    excludes: bool = Field(..., description="If True, having this mod excludes aircraft from AD")

    model_config = {
        "extra": "forbid",
        "json_schema_extra": {
            #include every property name present under `properties` for OpenAI
            "required": ["modification_id", "revision", "applied_in", "excludes"]
        }
    }


class MSNRange(BaseModel):
    start: int = Field(..., description="Start of MSN range (inclusive)")
    end: int = Field(..., description="End of MSN range (inclusive)")

    model_config = {
        "extra": "forbid",
        "json_schema_extra": {
            "required": ["start", "end"]
        }
    }


class MSNConstraint(BaseModel):
    specific_msns: Optional[List[int]] = Field(None, description="Specific MSNs affected")
    msn_ranges: Optional[List[MSNRange]] = Field(None, description="MSN ranges (inclusive) as objects with start/end")
    all_msns: bool = Field(True, description="If True, applies to all MSNs unless excluded")

    model_config = {
        "extra": "forbid",
        "json_schema_extra": {
            "required": ["specific_msns", "msn_ranges", "all_msns"]
        }
    }


#model applicability to ADs

class ModelApplicability(BaseModel):
    model: str = Field(..., description="Aircraft model designation (e.g., 'DC-10-30F')")
    variants: Optional[List[str]] = Field(None, description="Specific variants of the model (e.g., ['KC-10A', 'KDC-10']). If null, all variants are applicable.")
    msn_constraint: Optional[MSNConstraint] = Field(None, description="MSN-based constraints")
    modification_constraints: List[ModificationConstraint] = Field(
        default_factory=list,
        description="Modifications that affect applicability"
    )

    model_config = {
        "extra": "forbid",
        "json_schema_extra": {
            "required": ["model", "variants", "msn_constraint", "modification_constraints"]
        }
    }

#airworthiness directive representation

class ADRule(BaseModel):
    ad_id: str = Field(..., description="AD identifier (e.g., 'FAA-2025-23-53')")
    issuing_authority: Literal["FAA", "EASA"] = Field(..., description="Issuing authority")
    effective_date: str = Field(..., description="AD effective date (ISO format)")
    title: str = Field(..., description="Short description of the AD")
    applicable_models: List[ModelApplicability] = Field(..., description="List of affected aircraft models")

    #for quick lookups without parsing the full applicable_models
    model_set: List[str] = Field(default_factory=list, description="List of all model strings for lookups")

    _model_set: set = PrivateAttr(default_factory=set)

    model_config = {
        "extra": "forbid",
        "arbitrary_types_allowed": True,
        "json_schema_extra": {
            "required": [
                "ad_id",
                "issuing_authority",
                "effective_date",
                "title",
                "applicable_models",
                "model_set"
            ],
            "example": {
                "ad_id": "FAA-2025-23-53",
                "issuing_authority": "FAA",
                "effective_date": "2025-12-01",
                "title": "Nacelles/Pylons - Suspension of Flight Operations",
                "applicable_models": [
                    {
                        "model": "MD-11",
                        "msn_constraint": {"all_msns": True},
                        "modification_constraints": []
                    }
                ]
            }
        }
    }

    def model_post_init(self, __context__):
        #auto-populate model_set from applicable_models if empty
        if not self.model_set and self.applicable_models:
            self.model_set = [m.model for m in self.applicable_models]
        
        self._model_set = set(self.model_set or [])


class Aircraft(BaseModel):
    model: str = Field(..., description="Aircraft model")
    variant: Optional[str] = Field(None, description="Specific variant of the model (e.g., 'KC-10A')")
    msn: int = Field(..., description="Manufacturer Serial Number")
    modifications: List[str] = Field(default_factory=list, description="List of modifications applied (can include revisions)")

    model_config = {
        "extra": "forbid",
        "json_schema_extra": {
            "required": ["model", "variant", "msn", "modifications"]
        }
    }

    def has_modification(self, mod_id: str, revision: Optional[str] = None) -> bool:
        for mod in self.modifications:
            mod_lower = mod.lower()
            mod_id_lower = mod_id.lower()
            if mod == mod_id:
                if revision is None:
                    return True
                if revision.lower() in mod_lower:
                    return True
            if mod_id_lower in mod_lower:
                if revision is None:
                    return True
                if revision and revision.lower() in mod_lower:
                    return True
        return False


class EvaluationResult(BaseModel):
    aircraft: Aircraft
    ad_id: str
    is_applicable: bool
    reason: str = Field(..., description="Explanation of the decision")
    matched_model: Optional[str] = Field(None, description="Which model rule matched")

    model_config = {
        "extra": "forbid",
        "json_schema_extra": {
            "required": ["aircraft", "ad_id", "is_applicable", "reason", "matched_model"]
        }
    }