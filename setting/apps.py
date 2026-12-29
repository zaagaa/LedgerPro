from django.apps import AppConfig
from django.db.models.signals import post_delete, post_migrate


class SettingConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'setting'

    def ready(self):
        # Do not use the database here: it is too early, and Django warns about it
        from .default_template import install_default_template, recreate_default_template
        from .signals import setup_default_settings

        post_delete.connect(
            recreate_default_template, sender='pos.Print_Template', dispatch_uid='default_template_recreate'
        )
        post_migrate.connect(install_default_template, sender=self, dispatch_uid='default_template_install')
        post_migrate.connect(setup_default_settings, sender=self)
