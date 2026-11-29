"""Two roles per company: one super admin (companies.super_admin_id) and admins (everyone else in the company).

Existing data, in order:
1. Platform owners (no company) join the AVAIBE company (or the first company) and keep the database screens
   (/admin) through the new users.is_staff flag.
2. Each company's super admin is its longest-standing active owner, else its longest-standing active admin,
   else its longest-standing active person. Viewers and editors become admins.
3. Invitations to be a platform owner (no company) are deleted; other invitations become admin invitations.
4. users.role, users.can_switch_accounts and the matching invitation columns are dropped, and a company is
   required for every user and invitation.

created_by / created_at are not touched anywhere.
"""

import django.db.models.deletion
from django.db import migrations, models


def forwards(apps, schema_editor):
    User = apps.get_model("core", "User")
    Company = apps.get_model("core", "Company")
    Invitation = apps.get_model("core", "Invitation")

    orphans = User.objects.filter(company__isnull=True)
    if orphans.exists():
        home = Company.objects.filter(slug="avaibe").first() or Company.objects.order_by("id").first()
        if home is None:
            home = Company.objects.create(name="AVAIBE", slug="avaibe")
        orphans.update(company=home, is_staff=True)

    for company in Company.objects.all():
        people = User.objects.filter(company=company, is_active=True).order_by("created_at", "id")
        pick = people.filter(role="superadmin").first() or people.filter(role="admin").first() or people.first()
        if pick is not None:
            Company.objects.filter(id=company.id).update(super_admin=pick)

    Invitation.objects.filter(company__isnull=True).delete()
    # PostgreSQL: run the foreign-key checks for these updates now. Left pending, they would block the ALTER TABLE
    # steps below in the same transaction ("cannot ALTER TABLE because it has pending trigger events").
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute("SET CONSTRAINTS ALL IMMEDIATE")


class Migration(migrations.Migration):
    dependencies = [("core", "0029_signup_requests")]

    operations = [
        migrations.AddField(
            model_name="company",
            name="super_admin",
            field=models.OneToOneField(
                blank=True,
                db_column="super_admin_id",
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to="core.user",
            ),
        ),
        migrations.AddField(model_name="user", name="is_staff", field=models.BooleanField(default=False)),
        migrations.RunPython(forwards, migrations.RunPython.noop),
        migrations.RemoveConstraint(model_name="user", name="user_company_unless_superadmin"),
        migrations.RemoveField(model_name="user", name="role"),
        migrations.RemoveField(model_name="user", name="can_switch_accounts"),
        migrations.AlterField(
            model_name="user",
            name="company",
            field=models.ForeignKey(
                db_column="company_id", on_delete=django.db.models.deletion.PROTECT, related_name="users", to="core.company"
            ),
        ),
        migrations.RemoveField(model_name="invitation", name="role"),
        migrations.RemoveField(model_name="invitation", name="can_switch_accounts"),
        migrations.AlterField(
            model_name="invitation",
            name="company",
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="invitations", to="core.company"),
        ),
    ]
