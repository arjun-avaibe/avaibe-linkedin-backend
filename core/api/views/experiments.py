"""Tests on suggestions and ideas ("Try it"). The rules are in core/services/experiments.py.

  GET    experiments?account_id=      the page's tests, newest first (tests past their end date are ended first)
  POST   experiments                  start a test
  POST   experiments/<id>/posts       link exactly these posts to a running test
  POST   experiments/<id>/stop        end a running test early
  DELETE experiments/<id>             remove a test (e.g. started by mistake)
"""

from rest_framework.decorators import api_view
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from core.api.errors import NO_CONTENT, fail
from core.api.params import int_param, parse
from core.auth.permissions import allowed_account_ids, check_account
from core.common.timeutil import as_utc
from core.constants.learning import TEST_LIFT, TEST_METRICS, TEST_MIN_POSTS
from core.models import Experiment
from core.schemas.experiments import ExperimentIn, ExperimentPostsIn
from core.services import experiments
from core.services.experiments import ExperimentError


def _out(e: Experiment) -> dict:
    running = e.status == "running"
    result = experiments.measure(e) if running else e.result  # first: it may move the checkpoint and baseline
    return {
        "id": e.id,
        "key": e.key,
        "title": e.title,
        "metric": e.metric,
        "metric_label": TEST_METRICS.get(e.metric, e.metric),
        "checkpoint": e.checkpoint,
        "started_at": as_utc(e.started_at).isoformat(),
        "ends_on": e.ends_on.isoformat(),
        "finished_at": as_utc(e.finished_at).isoformat() if e.finished_at else None,
        "baseline": e.baseline,
        "baseline_posts": e.baseline_posts,
        "status": e.status,
        "result": result,
        "post_ids": sorted(p.id for p in e.posts.all()),
        "candidates": [
            {
                "id": p.id,
                "ref": p.ref,
                "published_at": as_utc(p.published_at).isoformat(),
                "format": p.format,
                "topic": p.topic,
                "caption": (p.caption or "")[:140],
            }
            for p in experiments.candidates(e)
        ]
        if running
        else [],
        "min_posts": TEST_MIN_POSTS,
        "lift_threshold": TEST_LIFT,
        "created_by": e.created_by.name or e.created_by.email if e.created_by_id else None,
    }


def _get(request, experiment_id: int) -> Experiment:
    e = Experiment.objects.filter(id=experiment_id, account_id__in=allowed_account_ids(request.user)).first()
    if e is None:
        raise NotFound("Test not found")
    check_account(request.user, e.account_id)
    return e


def _run(fn, *args):
    try:
        return fn(*args)
    except ExperimentError as err:
        fail(err.status, str(err))


@api_view(["GET", "POST"])
def experiment_list(request):
    if request.method == "GET":
        account_id = int_param(request, "account_id", required=True)
        check_account(request.user, account_id)
        experiments.finish_due(account_id)
        qs = Experiment.objects.filter(account_id=account_id).select_related("created_by").prefetch_related("posts").order_by("-started_at")
        return Response([_out(e) for e in qs])

    body = parse(ExperimentIn, request.data)
    check_account(request.user, body.account_id)
    e = _run(experiments.start, body.account_id, body.key, body.title, body.metric, body.weeks, request.user.id)
    return Response(_out(e), status=201)


@api_view(["POST"])
def experiment_posts(request, experiment_id: int):
    e = _get(request, experiment_id)
    body = parse(ExperimentPostsIn, request.data)
    _run(experiments.set_posts, e, body.post_ids)
    return Response(_out(e))


@api_view(["POST"])
def experiment_stop(request, experiment_id: int):
    e = _get(request, experiment_id)
    _run(experiments.stop, e)
    return Response(_out(e))


@api_view(["DELETE"])
def experiment_detail(request, experiment_id: int):
    _get(request, experiment_id).delete()
    return Response(status=NO_CONTENT)
