import uuid
from django.db import models as m

class Recipe(m.Model):
    id = m.UUIDField(primary_key=True,default=uuid.uuid4,editable=False,serialize=False)
    created = m.DateTimeField(auto_now_add=True)
    series = m.UUIDField(db_index=True)
    version = m.PositiveIntegerField()
    spec = m.JSONField()
    actor = m.ForeignKey("auth.User",related_name="+",on_delete=m.PROTECT)
    class Meta:
        constraints = [m.UniqueConstraint(fields=['series', 'version'],name="unique_flow_recipe")]

class Signal(m.Model):
    id = m.UUIDField(primary_key=True,default=uuid.uuid4,editable=False,serialize=False)
    created = m.DateTimeField(auto_now_add=True)
    project = m.ForeignKey("projects.Project",related_name="+",on_delete=m.PROTECT,null=True)
    service = m.ForeignKey("service.Record",related_name="+",on_delete=m.PROTECT,null=True)
    actor = m.ForeignKey("auth.User",related_name="+",on_delete=m.PROTECT)
    token = m.CharField(max_length=160,unique=True)
    name = m.CharField(max_length=80)
    occurred = m.DateTimeField()
    origin = m.CharField(max_length=48)
    context = m.JSONField()
    recipes = m.JSONField()
    chain = m.JSONField()
    processed = m.DateTimeField(null=True)
    retry = m.DateTimeField(null=True,db_index=True)
    failures = m.PositiveIntegerField(default=0)

    class Meta:
        constraints = [m.CheckConstraint(condition=m.Q(project__isnull=True,service__isnull=False)|m.Q(project__isnull=False,service__isnull=True),name="signal_one_subject")]

class Task(m.Model):
    id = m.UUIDField(primary_key=True,default=uuid.uuid4,editable=False,serialize=False)
    created = m.DateTimeField(auto_now_add=True)
    project = m.ForeignKey("projects.Project",related_name="+",on_delete=m.PROTECT,null=True)
    service = m.ForeignKey("service.Record",related_name="+",on_delete=m.PROTECT,null=True)
    signal = m.ForeignKey("workflows.Signal",related_name="+",on_delete=m.PROTECT)
    recipe = m.ForeignKey("workflows.Recipe",related_name="+",on_delete=m.PROTECT,null=True)
    slot = m.CharField(max_length=100)
    config = m.JSONField()
    state = m.CharField(max_length=40)
    activated = m.DateTimeField(null=True)
    original = m.DateTimeField(null=True)
    deadline = m.DateTimeField(null=True,db_index=True)
    completed = m.DateTimeField(null=True)
    escalated = m.DateTimeField(null=True, db_index=True)
    version = m.PositiveIntegerField(default=1)
    class Meta:
        constraints = [m.CheckConstraint(condition=m.Q(project__isnull=True,service__isnull=False)|m.Q(project__isnull=False,service__isnull=True),name="task_one_subject"),m.UniqueConstraint(fields=['signal', 'slot'],name="unique_flow_task")]

class Log(m.Model):
    id = m.UUIDField(primary_key=True,default=uuid.uuid4,editable=False,serialize=False)
    created = m.DateTimeField(auto_now_add=True)
    project = m.ForeignKey("projects.Project",related_name="+",on_delete=m.PROTECT,null=True)
    customer = m.ForeignKey("customers.Customer",related_name="+",on_delete=m.PROTECT,null=True)
    subject = m.UUIDField()
    actor = m.ForeignKey("auth.User",related_name="+",on_delete=m.PROTECT)
    action = m.CharField(max_length=80)
    reason = m.CharField(max_length=500,blank=True)
    changes = m.JSONField()

class Wire(m.Model):
    id = m.UUIDField(primary_key=True,default=uuid.uuid4,editable=False,serialize=False)
    created = m.DateTimeField(auto_now_add=True)
    project = m.ForeignKey("projects.Project",related_name="+",on_delete=m.PROTECT)
    source = m.ForeignKey("equipment.Asset",related_name="+",on_delete=m.PROTECT,null=True)
    destination = m.ForeignKey("equipment.Asset",related_name="+",on_delete=m.PROTECT,null=True)
    data = m.JSONField()
    removed = m.BooleanField(default=False)
