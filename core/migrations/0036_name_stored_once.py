"""A person's name is stored once, as first_name + last_name. users.name (the two joined, which could drift from
them) is dropped; the app shows "first last". People who only had the joined name get it split: the first word,
then the rest."""

from django.db import migrations


def split_names(apps, schema_editor):
    User = apps.get_model("core", "User")
    for u in User.objects.filter(first_name="").exclude(name__isnull=True).exclude(name=""):
        parts = u.name.split()
        if parts:
            User.objects.filter(id=u.id).update(first_name=parts[0][:100], last_name=" ".join(parts[1:])[:100])
    # PostgreSQL: run the foreign-key checks for these updates now, not at the end ("pending trigger events")
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute("SET CONSTRAINTS ALL IMMEDIATE")


class Migration(migrations.Migration):
    dependencies = [("core", "0035_audit_columns_link_people")]

    operations = [
        migrations.RunPython(split_names, migrations.RunPython.noop),
        migrations.RemoveField(model_name="user", name="name"),
    ]
