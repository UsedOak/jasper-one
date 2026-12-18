from django.db import migrations, models as m

class Migration(migrations.Migration):
    dependencies=[("projects","0002_identity")]
    operations=[
        migrations.RemoveConstraint("project","project_state"),
        migrations.AddConstraint("project",m.CheckConstraint(condition=m.Q(number__gt=0,status__in=["Planning","In progress","In review","On hold","Completed","Cancelled"]),name="project_state")),
    ]
