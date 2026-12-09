-- Views are recreated on every run (init_db). Plain standard SQL: runs on MySQL.

DROP VIEW IF EXISTS v_current_items;
CREATE VIEW v_current_items AS
SELECT i.snapshot_id, i.release_id, i.copy_no, i.date_added, i.folder,
       i.media_condition, i.sleeve_condition, i.notes, i.keep_field, i.keep_marked,
       r.artist, r.title, r.label, r.catalog_no, r.format, r.released_year
FROM snapshot_items i
JOIN releases r ON r.release_id = i.release_id
WHERE i.snapshot_id = (SELECT MAX(snapshot_id) FROM snapshots);

-- One row per release in the newest snapshot: the table Tableau reads.
DROP VIEW IF EXISTS v_release_dashboard;
CREATE VIEW v_release_dashboard AS
SELECT c.release_id, c.artist, c.title, c.label, c.catalog_no, c.format, c.released_year,
       COUNT(*)                                               AS copies,
       MIN(c.date_added)                                      AS first_added,
       SUM(COALESCE(c.keep_marked, 0))                        AS copies_kept,
       COUNT(*) - SUM(COALESCE(c.keep_marked, 0))             AS copies_sellable,
       -- keep = every copy is kept (a spare copy of a kept release can still be sold)
       CASE WHEN SUM(COALESCE(c.keep_marked, 0)) = COUNT(*)
              OR COALESCE(k.keep, 0) = 1 THEN 1 ELSE 0 END    AS keep,
       k.reason                                               AS keep_reason,
       e.fetch_status, e.genres, e.styles, e.community_have, e.community_want,
       e.rating_avg, e.num_for_sale, e.lowest_price, e.currency, e.fetched_at
FROM v_current_items c
LEFT JOIN keep_flags k          ON k.release_id = c.release_id
LEFT JOIN release_enrichment e  ON e.release_id = c.release_id
GROUP BY c.release_id, c.artist, c.title, c.label, c.catalog_no, c.format, c.released_year,
         k.keep, k.reason,
         e.fetch_status, e.genres, e.styles, e.community_have, e.community_want,
         e.rating_avg, e.num_for_sale, e.lowest_price, e.currency, e.fetched_at;
