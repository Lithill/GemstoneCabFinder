import unittest
from unittest.mock import patch
from requests import Response
from requests.exceptions import HTTPError
from favourite_feed.refresh import batch_images


class BatchImageTests(unittest.TestCase):
    def test_batch_and_missing_images(self):
        image = {"listing_image_id": 12, "url_fullxfull": "https://example.com/photo"}
        with patch("favourite_feed.refresh.etsy_get", return_value={"results": [
            {"listing_id": 1, "images": [image]},
            {"listing_id": 2, "images": None},
        ]}) as get:
            self.assertEqual(batch_images([1, 2, 3]), {1: [image]})
            get.assert_called_once_with("listings/batch", {"listing_ids": "1,2,3", "includes": "Images"})

    def test_single_does_not_waste_batch_request(self):
        with patch("favourite_feed.refresh.etsy_get") as get:
            self.assertEqual(batch_images([1]), {})
            get.assert_not_called()

    def test_unsupported_batch_falls_back(self):
        response = Response()
        response.status_code = 400
        with patch("favourite_feed.refresh.etsy_get", side_effect=HTTPError(response=response)):
            self.assertEqual(batch_images([1, 2]), {})

    def test_rate_limit_is_not_swallowed(self):
        with patch("favourite_feed.refresh.etsy_get", side_effect=RuntimeError("Etsy API rate limit reached")):
            with self.assertRaisesRegex(RuntimeError, "rate limit"):
                batch_images([1, 2])
