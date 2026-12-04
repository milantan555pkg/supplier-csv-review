from io import StringIO
from pathlib import Path
import csv
import unittest

from review_catalog import read_rows, review


class CatalogReview(unittest.TestCase):
    def test_absent_ids_and_conflict_locality(self):
        with Path(__file__).with_name("example.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(review(read_rows(stream)))
        self.assertEqual(rows, [
            ("BATCH", "1", "CASE-01", "hold", "R3_VARIANT_COLLISION", ""),
            ("BATCH", "2", "case-01", "hold", "R3_VARIANT_COLLISION", ""),
            ("BATCH", "3", "CASE-02", "draft", "", "G-BATCH-CASE-02"),
        ])

    def test_group_ids_join_only_within_scope(self):
        rows = read_rows(StringIO(
            "case_id,row_id,product_key,title,sku,color,unit_price\n"
            "A,1,B-C,Same,X1,Navy,4\n"
            "a,2,b-c,Other,X1, navy ,4.00\n"
            "A-B,1,C,Same,X1,Navy,4\n"
            "A,3,B-C,Same,X1,,NaN\n"
        ))
        self.assertEqual([r[-2:] for r in review(rows)], [
            ("", "G-A-B-C"), ("", "G-A-B-C"), ("", "G-A-B-C~2"), ("R1_MISSING_FIELD", ""),
        ])

    def test_remaining_rows_rule(self):
        # A row held by an earlier check is set aside before the later
        # checks, so it cannot trigger a colour collision or a price
        # conflict for another row.
        rows = read_rows(StringIO(
            "case_id,row_id,product_key,title,sku,color,unit_price\n"
            # OV1: R2-held rows must not trigger a colour collision.
            "OV1,R01,PK-A,Alpha Widget,SH-1,Red,10.00\n"
            "OV1,R02,PK-B,Beta Widget,SH-1,Red,10.00\n"
            "OV1,R03,PK-A,Alpha Widget,OT-1,Red,10.00\n"
            "OV1,R04,PK-A,Alpha Widget,OT-2,Blue,10.00\n"
            # OV2: a row carrying the reused SKU stays R2, never R4.
            "OV2,R01,PK-A,Alpha Widget,SH-1,Red,10.00\n"
            "OV2,R02,PK-B,Beta Widget,SH-1,Red,10.00\n"
            "OV2,R03,PK-A,Alpha Widget,SH-1,Red,11.00\n"
            "OV2,R04,PK-A,Alpha Widget,OT-1,Blue,10.00\n"
            # OV3: keys normalizing to the same pair share one group ID.
            "OV3,R01,PK-A,Alpha Widget,AW-1,Red,10.00\n"
            " ov3 ,R02, pk-a ,Alpha Widget,AW-2,Blue,10.00\n"
            "OV3,R03,PK-A,Alpha Widget,AW-3,Green,10.00\n"
            # OV4: R4 still fires among remaining rows after R2 set-aside.
            "OV4,R01,PK-A,Alpha Widget,SH-1,Red,10.00\n"
            "OV4,R02,PK-B,Beta Widget,SH-1,Red,10.00\n"
            "OV4,R03,PK-A,Alpha Widget,OT-1,Red,11.00\n"
            "OV4,R04,PK-A,Alpha Widget,OT-1,Red,12.00\n"
        ))
        self.assertEqual(list(review(rows)), [
            ("OV1", "R01", "PK-A", "hold", "R2_SKU_REUSED", ""),
            ("OV1", "R02", "PK-B", "hold", "R2_SKU_REUSED", ""),
            ("OV1", "R03", "PK-A", "draft", "", "G-OV1-PK-A"),
            ("OV1", "R04", "PK-A", "draft", "", "G-OV1-PK-A"),
            ("OV2", "R01", "PK-A", "hold", "R2_SKU_REUSED", ""),
            ("OV2", "R02", "PK-B", "hold", "R2_SKU_REUSED", ""),
            ("OV2", "R03", "PK-A", "hold", "R2_SKU_REUSED", ""),
            ("OV2", "R04", "PK-A", "draft", "", "G-OV2-PK-A"),
            ("OV3", "R01", "PK-A", "draft", "", "G-OV3-PK-A"),
            ("ov3", "R02", "pk-a", "draft", "", "G-OV3-PK-A"),
            ("OV3", "R03", "PK-A", "draft", "", "G-OV3-PK-A"),
            ("OV4", "R01", "PK-A", "hold", "R2_SKU_REUSED", ""),
            ("OV4", "R02", "PK-B", "hold", "R2_SKU_REUSED", ""),
            ("OV4", "R03", "PK-A", "hold", "R4_PRICE_CONFLICT", ""),
            ("OV4", "R04", "PK-A", "hold", "R4_PRICE_CONFLICT", ""),
        ])

    def test_practice_pack_when_available(self):
        directory = Path(__file__).parent / "fixtures"
        if not directory.is_dir():
            self.skipTest("download the fixture pack using the link in README.md")
        with (directory / "supplier_rows.csv").open(encoding="utf-8", newline="") as stream:
            actual = list(review(read_rows(stream)))
        with (directory / "expected_review.csv").open(encoding="utf-8", newline="") as stream:
            expected = [tuple(row[:6]) for row in list(csv.reader(stream))[1:]]
        self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()
