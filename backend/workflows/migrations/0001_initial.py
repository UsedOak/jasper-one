import uuid
from django.db import models as m
from django.db import migrations

class Migration(migrations.Migration):
    dependencies=[('projects','0003_cancelled')]
    operations=[
        migrations.CreateModel(name="Recipe",fields=[
            ("id",m.UUIDField(primary_key=True,default=uuid.uuid4,editable=False,serialize=False)),
            ("created",m.DateTimeField(auto_now_add=True)),
            ("series",m.UUIDField(db_index=True)),
            ("version",m.PositiveIntegerField()),
            ("spec",m.JSONField()),
            ("actor",m.ForeignKey("auth.User",related_name="+",on_delete=m.PROTECT)),
        ],options={"constraints":[m.UniqueConstraint(fields=['series', 'version'],name="unique_flow_recipe")]}),
        migrations.CreateModel(name="Signal",fields=[
            ("id",m.UUIDField(primary_key=True,default=uuid.uuid4,editable=False,serialize=False)),
            ("created",m.DateTimeField(auto_now_add=True)),
            ("project",m.ForeignKey("projects.Project",related_name="+",on_delete=m.PROTECT)),
            ("actor",m.ForeignKey("auth.User",related_name="+",on_delete=m.PROTECT)),
            ("token",m.CharField(max_length=160,unique=True)),
            ("name",m.CharField(max_length=80)),
            ("occurred",m.DateTimeField()),
            ("origin",m.CharField(max_length=48)),
            ("context",m.JSONField()),
            ("recipes",m.JSONField()),
            ("chain",m.JSONField()),
            ("processed",m.DateTimeField(null=True)),
            ("retry",m.DateTimeField(null=True,db_index=True)),
            ("failures",m.PositiveIntegerField(default=0)),
        ]),
        migrations.CreateModel(name="Task",fields=[
            ("id",m.UUIDField(primary_key=True,default=uuid.uuid4,editable=False,serialize=False)),
            ("created",m.DateTimeField(auto_now_add=True)),
            ("project",m.ForeignKey("projects.Project",related_name="+",on_delete=m.PROTECT)),
            ("signal",m.ForeignKey("workflows.Signal",related_name="+",on_delete=m.PROTECT)),
            ("recipe",m.ForeignKey("workflows.Recipe",related_name="+",on_delete=m.PROTECT,null=True)),
            ("slot",m.CharField(max_length=100)),
            ("config",m.JSONField()),
            ("state",m.CharField(max_length=40)),
            ("activated",m.DateTimeField(null=True)),
            ("original",m.DateTimeField(null=True)),
            ("deadline",m.DateTimeField(null=True,db_index=True)),
            ("completed",m.DateTimeField(null=True)),
            ("version",m.PositiveIntegerField(default=1)),
        ],options={"constraints":[m.UniqueConstraint(fields=['signal', 'slot'],name="unique_flow_task")]}),
        migrations.CreateModel(name="Log",fields=[
            ("id",m.UUIDField(primary_key=True,default=uuid.uuid4,editable=False,serialize=False)),
            ("created",m.DateTimeField(auto_now_add=True)),
            ("project",m.ForeignKey("projects.Project",related_name="+",on_delete=m.PROTECT,null=True)),
            ("customer",m.ForeignKey("customers.Customer",related_name="+",on_delete=m.PROTECT,null=True)),
            ("subject",m.UUIDField()),
            ("actor",m.ForeignKey("auth.User",related_name="+",on_delete=m.PROTECT)),
            ("action",m.CharField(max_length=80)),
            ("reason",m.CharField(max_length=500,blank=True)),
            ("changes",m.JSONField()),
        ]),
        migrations.CreateModel(name="Wire",fields=[
            ("id",m.UUIDField(primary_key=True,default=uuid.uuid4,editable=False,serialize=False)),
            ("created",m.DateTimeField(auto_now_add=True)),
            ("project",m.ForeignKey("projects.Project",related_name="+",on_delete=m.PROTECT)),
            ("source",m.ForeignKey("equipment.Asset",related_name="+",on_delete=m.PROTECT,null=True)),
            ("destination",m.ForeignKey("equipment.Asset",related_name="+",on_delete=m.PROTECT,null=True)),
            ("data",m.JSONField()),
            ("removed",m.BooleanField(default=False)),
        ]),
        migrations.RunSQL("""
        CREATE FUNCTION preserve_workflow_history() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Workflow history is append-only';
        END $$;
        CREATE TRIGGER workflow_log_guard BEFORE UPDATE OR DELETE ON workflows_log FOR EACH ROW EXECUTE FUNCTION preserve_workflow_history();
        CREATE TRIGGER workflow_recipe_guard BEFORE UPDATE OR DELETE ON workflows_recipe FOR EACH ROW EXECUTE FUNCTION preserve_workflow_history();
        CREATE TRIGGER workflow_task_guard BEFORE UPDATE OR DELETE ON workflows_task FOR EACH ROW EXECUTE FUNCTION protect_project_identity();
        CREATE TRIGGER workflow_signal_guard BEFORE UPDATE OR DELETE ON workflows_signal FOR EACH ROW EXECUTE FUNCTION protect_project_identity();
        ""","DROP TRIGGER workflow_log_guard ON workflows_log; DROP TRIGGER workflow_recipe_guard ON workflows_recipe; DROP TRIGGER workflow_task_guard ON workflows_task; DROP TRIGGER workflow_signal_guard ON workflows_signal; DROP FUNCTION preserve_workflow_history();"),
    ]
