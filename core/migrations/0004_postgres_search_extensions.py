from django.db import migrations


def create_search_extensions(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    schema_editor.execute('CREATE EXTENSION IF NOT EXISTS pg_trgm;')
    schema_editor.execute('CREATE EXTENSION IF NOT EXISTS unaccent;')


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0003_user_avatar'),
    ]

    operations = [
        migrations.RunPython(create_search_extensions, migrations.RunPython.noop),
    ]
