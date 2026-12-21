from dataclasses import dataclass, field
from typing import Dict, List, Set, Tuple


class AuthorizationError(PermissionError):
    """Raised when a user is not permitted to view review progress."""


@dataclass(frozen=True)
class User:
    user_id: str
    name: str
    roles_by_conference: Dict[str, Set[str]] = field(default_factory=dict)


@dataclass(frozen=True)
class Submission:
    submission_id: str
    conference_id: str
    title: str
    status: str  # e.g. "SUBMITTED", "UNDER_REVIEW", "WITHDRAWN"


@dataclass(frozen=True)
class Assignment:
    assignment_id: str
    submission_id: str
    reviewer_id: str


@dataclass(frozen=True)
class Review:
    assignment_id: str
    overall_score: int
    status: str  # e.g. "DRAFT", "SUBMITTED"


def get_review_progress(
    actor: User,
    conference_id: str,
    submissions: List[Submission],
    assignments: List[Assignment],
    reviews: List[Review],
    chair_conflicts: Dict[str, Set[str]] | None = None,
) -> Dict[str, object]:
    """
    Return review progress for a conference (FR-REV-05).

    Enforces:
    - SR-ACZ-01: Only a Chair of the target conference may view progress.
    - SR-ACZ-05: A conflicted chair does not see conflicted submissions.
    - FR-REV-01 / FR-SUB-04: Withdrawn submissions are excluded.
    """
    roles = actor.roles_by_conference.get(conference_id, set())
    if "chair" not in roles:
        raise AuthorizationError(
            f"User {actor.user_id} is not a chair for conference {conference_id}."
        )

    conflicted_submissions = (chair_conflicts or {}).get(actor.user_id, set())

    active_submissions = {
        sub.submission_id: sub
        for sub in submissions
        if sub.conference_id == conference_id
        and sub.status != "WITHDRAWN"
        and sub.submission_id not in conflicted_submissions
    }

    submitted_assignment_ids = {
        rev.assignment_id for rev in reviews if rev.status == "SUBMITTED"
    }

    per_submission: Dict[str, Dict[str, object]] = {
        sub_id: {
            "title": sub.title,
            "assigned": 0,
            "received": 0,
            "missing_reviewers": [],
        }
        for sub_id, sub in active_submissions.items()
    }
    missing_reviews: List[Tuple[str, str]] = []
    reviewers_with_outstanding: Dict[str, List[str]] = {}

    for asg in assignments:
        if asg.submission_id not in active_submissions:
            continue

        entry = per_submission[asg.submission_id]
        entry["assigned"] += 1

        if asg.assignment_id in submitted_assignment_ids:
            entry["received"] += 1
        else:
            entry["missing_reviewers"].append(asg.reviewer_id)
            missing_reviews.append((asg.submission_id, asg.reviewer_id))
            reviewers_with_outstanding.setdefault(asg.reviewer_id, []).append(
                asg.submission_id
            )

    return {
        "per_submission": per_submission,
        "missing_reviews": missing_reviews,
        "reviewers_with_outstanding": reviewers_with_outstanding,
    }


if __name__ == "__main__":
    chair = User("u-chair", "Dr. Chair", {"eamt-2028": {"chair"}})
    mock_submissions = [
        Submission("sub-1", "eamt-2028", "Neural MT Security", "UNDER_REVIEW"),
        Submission("sub-2", "eamt-2028", "Prompt Injection in CMTs", "UNDER_REVIEW"),
        Submission("sub-3", "eamt-2028", "Withdrawn Paper", "WITHDRAWN"),
    ]
    mock_assignments = [
        Assignment("asg-1", "sub-1", "rev-a"),
        Assignment("asg-2", "sub-1", "rev-b"),
        Assignment("asg-3", "sub-2", "rev-b"),
        Assignment("asg-4", "sub-3", "rev-a"),
    ]
    mock_reviews = [
        Review("asg-1", overall_score=4, status="SUBMITTED"),
        Review("asg-3", overall_score=3, status="DRAFT"),
    ]

    report = get_review_progress(
        actor=chair,
        conference_id="eamt-2028",
        submissions=mock_submissions,
        assignments=mock_assignments,
        reviews=mock_reviews,
    )
    print(report)