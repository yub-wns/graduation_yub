#스키마 단일화

ANALYSIS_SCHEMA = {
    "name": "resume_coverletter_analysis",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "has_resume": {"type": "boolean"},
            "has_cover_letter": {"type": "boolean"},
            "resume": {
                "type": ["object", "null"],
                "additionalProperties": False,
                "properties": {
                    "summary": {"type": "string"},
                    "strengths": {"type": "array", "items": {"type": "string"}},
                    "missing_skills": {"type": "array", "items": {"type": "string"}},
                    "skill_recommendations": {"type": "array", "items": {"type": "string"}},
                    "score": {"type": "integer", "minimum": 0, "maximum": 100},
                },
                "required": ["summary", "strengths", "missing_skills", "skill_recommendations", "score"],
            },
            "cover_letter": {
                "type": ["object", "null"],
                "additionalProperties": False,
                "properties": {
                    "support_motivation_feedback": {"type": "array", "items": {"type": "string"}},
                    "personality_pros_cons_feedback": {"type": "array", "items": {"type": "string"}},
                    "aspiration_feedback": {"type": "array", "items": {"type": "string"}},
                    "rewrite_suggestions": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "properties": {
                                "before": {"type": "string"},
                                "after": {"type": "string"},
                                "reason": {"type": "string"},
                            },
                            "required": ["before", "after", "reason"],
                        },
                    },
                    "score": {"type": "integer", "minimum": 0, "maximum": 100},
                },
                "required": ["support_motivation_feedback", "personality_pros_cons_feedback", "aspiration_feedback", "rewrite_suggestions", "score"],
            },
            "total_score": {"type": "integer", "minimum": 0, "maximum": 100},
        },
        "required": ["has_resume", "has_cover_letter", "resume", "cover_letter", "total_score"],
    },
}