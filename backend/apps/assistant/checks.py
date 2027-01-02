from django.core.checks import Warning, register


@register()
def assistant_modules(app_configs, **kwargs):
    from .registry import catalog

    return [Warning(f"Assistant module not loaded: {error}", id="assistant.W001") for error in catalog().errors]
