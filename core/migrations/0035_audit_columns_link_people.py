"""Who ran a Claude feature, edited knowledge or a page document, or decided on a suggestion: stored as a link to the
person (users.id, SET_NULL) instead of a copy of their email. Deleting an account then leaves no email behind, and
a changed email never breaks the history. Existing emails are matched to people; unknown ones become empty."""

from django.conf import settings
from django.db import migrations, models

COLUMNS = [
    ("airun", "created_by"),
    ("knowledgesource", "created_by"),
    ("knowledgesource", "updated_by"),
    ("accountdoc", "updated_by"),
    ("suggestiondecision", "decided_by"),
]


def link_people(apps, schema_editor):
    User = apps.get_model("core", "User")
    ids = {email.lower(): pk for pk, email in User.objects.values_list("id", "email")}
    for model_name, field in COLUMNS:
        Model = apps.get_model("core", model_name)
        for pk, email in Model.objects.exclude(**{f"{field}_email": None}).values_list("id", f"{field}_email"):
            user_id = ids.get((email or "").strip().lower())
            if user_id:
                Model.objects.filter(id=pk).update(**{f"{field}_id": user_id})
    # PostgreSQL: run the foreign-key checks for these updates now, not at the end ("pending trigger events")
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute("SET CONSTRAINTS ALL IMMEDIATE")


def person(column: str):
    return models.ForeignKey(
        blank=True, db_column=column, null=True, on_delete=models.deletion.SET_NULL, related_name="+", to=settings.AUTH_USER_MODEL
    )


class Migration(migrations.Migration):
    dependencies = [("core", "0034_hashed_rate_limits"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]

    operations = (
        [migrations.RenameField(model_name=m, old_name=f, new_name=f"{f}_email") for m, f in COLUMNS]
        + [migrations.AddField(model_name=m, name=f, field=person(f)) for m, f in COLUMNS]
        + [migrations.RunPython(link_people, migrations.RunPython.noop)]
        + [migrations.RemoveField(model_name=m, name=f"{f}_email") for m, f in COLUMNS]
    )
