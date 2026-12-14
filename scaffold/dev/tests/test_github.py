import json
import unittest

from dev.fake_github import FakeGitHub
from firstsession.github import GhError, GhMissing, GitHub


class Client(unittest.TestCase):
    def test_request_builds_the_gh_call_and_sends_json_on_stdin(self):
        seen = []
        def runner(argv, stdin):
            seen.append((argv, stdin))
            return 0, 'HTTP/1.1 201 Created\nX-A: b\n\n{"number": 7}', ""
        title = 'A `b` "c" | é'
        r = GitHub("octo", "demo", runner).request("POST", "issues", {"title": title})
        self.assertEqual(seen[0][0], ["gh", "api", "--include", "--method", "POST",
                                      "repos/octo/demo/issues", "--input", "-"])
        self.assertEqual(json.loads(seen[0][1]), {"title": title})
        self.assertEqual((r.status, r.data, r.ok), (201, {"number": 7}, True))

    def test_empty_path_is_the_repository(self):
        seen = []
        GitHub("octo", "demo", lambda a, s: (seen.append(a), (0, "HTTP/1.1 200 OK\n\n{}", ""))[1]).request("GET", "")
        self.assertEqual(seen[0], ["gh", "api", "--include", "--method", "GET", "repos/octo/demo"])

    def test_error_status_is_returned_not_raised(self):
        r = GitHub("octo", "demo", lambda a, s: (1, 'HTTP/1.1 403 Forbidden\n\n{"message":"nope"}', "gh: nope")).request("GET", "x")
        self.assertEqual((r.status, r.ok, r.refused, r.message), (403, False, True, "nope"))

    def test_empty_body_is_none(self):
        r = GitHub("octo", "demo", lambda a, s: (0, "HTTP/1.1 204 No Content\n\n", "")).request("GET", "x")
        self.assertEqual((r.status, r.data), (204, None))

    def test_no_http_response_raises_gh_error(self):
        with self.assertRaisesRegex(GhError, "connection reset"):
            GitHub("octo", "demo", lambda a, s: (1, "", "connection reset")).request("GET", "x")

    def test_a_body_that_is_not_json_raises_gh_error(self):
        with self.assertRaisesRegex(GhError, "HTTP 502"):
            GitHub("octo", "demo", lambda a, s: (1, "HTTP/1.1 502 Bad Gateway\n\n<html>Bad gateway</html>", "")).request("GET", "x")

    def test_missing_gh_raises(self):
        def runner(a, s): raise FileNotFoundError("gh")
        with self.assertRaises(GhMissing):
            GitHub("octo", "demo", runner).request("GET", "x")

    def test_get_all_pages_until_a_short_page(self):
        fake = FakeGitHub()
        for i in range(150):
            fake.handle("POST", "labels", {"name": f"l{i}", "description": "", "color": "ffffff"})
        r = GitHub("octo", "demo", fake.runner).get_all("labels")
        self.assertEqual(len(r.data), 150)
        self.assertEqual([p for m, p, b in fake.calls if m == "GET"],
                         ["labels?per_page=100&page=1", "labels?per_page=100&page=2"])

    def test_get_all_returns_the_first_error(self):
        fake = FakeGitHub(); fake.refuse.add(("GET", "labels"))
        self.assertEqual(GitHub("octo", "demo", fake.runner).get_all("labels").status, 403)


if __name__ == "__main__":
    unittest.main()
