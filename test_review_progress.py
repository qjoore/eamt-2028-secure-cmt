import unittest

from review_progress import (
    Assignment,
    AuthorizationError,
    Review,
    Submission,
    User,
    get_review_progress,
)


class TestReviewProgress(unittest.TestCase):
    def setUp(self) -> None:
        self.chair = User("u-chair", "Chair", {"eamt-2028": {"chair"}})
        self.other_chair = User("u-other", "Other Chair", {"other-conf": {"chair"}})
        self.reviewer = User("u-rev", "Reviewer", {"eamt-2028": {"reviewer"}})

        self.submissions = [
            Submission("sub-1", "eamt-2028", "Paper One", "UNDER_REVIEW"),
            Submission("sub-2", "eamt-2028", "Paper Two", "UNDER_REVIEW"),
            Submission("sub-3", "eamt-2028", "Paper Three", "WITHDRAWN"),
        ]
        self.assignments = [
            Assignment("asg-1", "sub-1", "rev-1"),
            Assignment("asg-2", "sub-1", "rev-2"),
            Assignment("asg-3", "sub-2", "rev-2"),
            Assignment("asg-4", "sub-3", "rev-1"),
        ]
        self.reviews = [
            Review("asg-1", overall_score=4, status="SUBMITTED"),
            Review("asg-3", overall_score=2, status="DRAFT"),
        ]

    def test_identifies_missing_reviews_and_outstanding_reviewers(self) -> None:
        result = get_review_progress(
            self.chair,
            "eamt-2028",
            self.submissions,
            self.assignments,
            self.reviews,
        )

        self.assertEqual(result["per_submission"]["sub-1"]["assigned"], 2)
        self.assertEqual(result["per_submission"]["sub-1"]["received"], 1)
        self.assertEqual(
            result["per_submission"]["sub-1"]["missing_reviewers"], ["rev-2"]
        )
        # Draft reviews still count as missing
        self.assertEqual(
            result["missing_reviews"], [("sub-1", "rev-2"), ("sub-2", "rev-2")]
        )
        self.assertEqual(
            result["reviewers_with_outstanding"], {"rev-2": ["sub-1", "sub-2"]}
        )

    def test_excludes_withdrawn_submissions(self) -> None:
        result = get_review_progress(
            self.chair,
            "eamt-2028",
            self.submissions,
            self.assignments,
            self.reviews,
        )
        self.assertNotIn("sub-3", result["per_submission"])

    def test_all_reviews_submitted_returns_no_missing(self) -> None:
        completed_reviews = [
            Review("asg-1", overall_score=4, status="SUBMITTED"),
            Review("asg-2", overall_score=5, status="SUBMITTED"),
            Review("asg-3", overall_score=3, status="SUBMITTED"),
        ]
        result = get_review_progress(
            self.chair,
            "eamt-2028",
            self.submissions,
            self.assignments,
            completed_reviews,
        )
        self.assertEqual(result["missing_reviews"], [])
        self.assertEqual(result["reviewers_with_outstanding"], {})

    def test_non_chair_is_denied_access(self) -> None:
        with self.assertRaises(AuthorizationError):
            get_review_progress(
                self.reviewer,
                "eamt-2028",
                self.submissions,
                self.assignments,
                self.reviews,
            )

    def test_chair_from_other_conference_is_denied_access(self) -> None:
        with self.assertRaises(AuthorizationError):
            get_review_progress(
                self.other_chair,
                "eamt-2028",
                self.submissions,
                self.assignments,
                self.reviews,
            )

    def test_conflicted_chair_cannot_see_conflicted_submission(self) -> None:
        conflicts = {"u-chair": {"sub-2"}}
        result = get_review_progress(
            self.chair,
            "eamt-2028",
            self.submissions,
            self.assignments,
            self.reviews,
            chair_conflicts=conflicts,
        )
        self.assertIn("sub-1", result["per_submission"])
        self.assertNotIn("sub-2", result["per_submission"])
        self.assertEqual(result["missing_reviews"], [("sub-1", "rev-2")])


if __name__ == "__main__":
    unittest.main()