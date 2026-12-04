# Supplier CSV review

An offline command-line tool for the fictional Speedbot practice policy. It uses the Python 3.10+ standard library and emits one decision per data row in input order.

```text
python review_catalog.py example.csv > reviewed.csv
python -m unittest -v test_review_catalog.py
```

The example omits both optional ID columns. Its first two records share a product key and the same normalized colour under distinct SKUs, so both are held as `R3_VARIANT_COLLISION`. The third is an unrelated draft. A single batch uses `BATCH`, and missing `row_id` columns are numbered from `1`. ID columns that are present must supply a value in each row.

The required headers are `product_key,title,sku,color,unit_price`. The output is `case_id,row_id,product_key,decision,reason_code,draft_group_id`. Data rows with missing values or an invalid finite decimal price receive `R1_MISSING_FIELD` and do not enter the conflict checks. Among complete rows, the precedence is SKU reuse across product keys, distinct SKUs for a normalized colour, and numeric price conflict within one variant. A row held by an earlier check is set aside before the later checks, so it cannot trigger a colour collision or a price conflict for another row: the colour check runs only over rows not held for SKU reuse, and the price check runs only over rows held by neither of the earlier checks. `title` is required but does not participate in grouping. Identifiers and colours compare after whitespace normalization and Unicode case folding. Group IDs use the first complete row’s display spelling per normalized case and product key, with a suffix if two distinct groups would have the same display ID.

Fix note: the upstream commit `2daeb304` built the colour and price maps over all complete rows, so a row held for SKU reuse could still trigger a later colour collision (for example, an R2-held row sharing a colour with a third row held that third row as `R3_VARIANT_COLLISION` even though the held row was already set aside). This fork sets held rows aside as described above; the change is confined to `review()` in `review_catalog.py`, and `test_remaining_rows_rule` in `test_review_catalog.py` covers it (OV1–OV4).

Input uses comma-separated UTF-8, with an optional BOM. Malformed structure, missing headers and duplicate nonblank case/row identities exit with code 2 and write the error to standard error. A successfully reviewed file exits 0 even if some rows are held.

The tool implements the exercise. It does not publish or import products. The repository code and sample are MIT-licensed. The separately published reference pack remains under CC BY 4.0. [Speedbot practice brief and reference pack](https://speedbot.dev/topics/post_21a48bec781d45c39cd8944383226d90)
