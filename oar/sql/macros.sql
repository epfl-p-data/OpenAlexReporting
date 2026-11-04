-- Indicator query installed into every OAR database, and run by oar.indicators.
-- oar.indicators substitutes the braced tokens below. The rest is SQL.
--
-- Counting follows OAM. Full gives every work weight 1. Fractional gives it
-- 1/institutions_distinct_count. Impact uses scored works: a normalised score is present. Papers in a cohort
-- smaller than 500 have NULL scores, so they stay in the publication counts
-- and drop out of every impact average. Collaboration and open access use
-- every work.
-- A percentile of 1 is the most cited paper in its cohort. percentile_incites
-- flips it, so 0 is the most cited, which is how InCites reads a percentile.

WITH ids AS (
    ${scope}
),
${collab},
weights AS (
    SELECT
        b.work_id,
        b.publication_year,
        b.subfield,
        b.is_proceedings,
        b.oa_status,
        b.work_type,
        b.citations,
        b.ncs,
        b.pct,
        b.top10,
        b.top1,
        b.in_impact,
        coalesce(c.n_inst, 0) AS n_inst,
        coalesce(c.n_countries, 0) AS n_countries,
        coalesce(c.has_industry, false) AS has_industry,
        coalesce(c.n_countries, 0) >= 2 AS is_international,
        coalesce(c.n_inst, 0) >= 2 AND coalesce(c.n_countries, 0) = 1 AS is_domestic,
        coalesce(c.n_inst, 0) = 1 AND coalesce(c.n_countries, 0) <= 1 AS is_single,
        CASE WHEN b.oa_status IN ('gold', 'diamond') THEN 1 ELSE 0 END AS oa_gold,
        CASE WHEN b.oa_status = 'hybrid' THEN 1 ELSE 0 END AS oa_hybrid,
        CASE WHEN b.oa_status = 'bronze' THEN 1 ELSE 0 END AS oa_bronze,
        CASE WHEN b.oa_status = 'green' THEN 1 ELSE 0 END AS oa_green,
        CASE WHEN b.oa_status = 'closed' THEN 1 ELSE 0 END AS oa_closed,
        CASE WHEN b.n_metric > 0 THEN 1.0 / b.n_metric END AS w_impact,
        CASE
            WHEN b.n_metric > 0 THEN 1.0 / b.n_metric
            WHEN c.n_inst > 0 THEN 1.0 / c.n_inst
        END AS w_frac,
        coalesce(l.any_repo, false) AS any_repo,
        coalesce(l.submitted, false) AS submitted,
        coalesce(l.accepted, false) AS accepted,
        coalesce(l.published, false) AS published
    FROM (
        SELECT
            i.work_id,
            a.publication_year,
            a.subfield,
            a.is_proceedings,
            a.oa_status,
            a.work_type,
            m.citations,
            m.ncs,
            m.citation_normalized_percentile AS pct,
            coalesce(m.is_in_top_10_percent, false) AS top10,
            coalesce(m.is_in_top_1_percent, false) AS top1,
            m.institutions_distinct_count AS n_metric,
            (m.ncs IS NOT NULL) AS in_impact
        FROM ids i
        LEFT JOIN works_attrs a ON a.work_id = i.work_id
        LEFT JOIN work_metrics m ON m.work_id = i.work_id
    ) b
    LEFT JOIN collab c ON c.work_id = b.work_id
    LEFT JOIN (
        SELECT
            work_id,
            bool_or(source_type = 'repository') AS any_repo,
            bool_or(source_type = 'repository' AND version = 'submittedVersion') AS submitted,
            bool_or(source_type = 'repository' AND version = 'acceptedVersion') AS accepted,
            bool_or(source_type = 'repository' AND version = 'publishedVersion') AS published
        FROM work_locations
        GROUP BY work_id
    ) l ON l.work_id = b.work_id
),
agg AS (
    SELECT
        ${group_select}
        -- P_all counts every work, of every OpenAlex type, including datasets and software.
        count(*) AS P_all,
        count(*) FILTER (WHERE in_impact) AS P_scored,

        sum(citations) FILTER (WHERE in_impact) AS TCS_full,
        sum(citations) FILTER (WHERE in_impact)
            / nullif(count(*) FILTER (WHERE in_impact), 0) AS MCS_full,
        sum(ncs) FILTER (WHERE in_impact)
            / nullif(count(*) FILTER (WHERE in_impact), 0) AS MNCS_full,
        100.0 * count(*) FILTER (WHERE in_impact AND citations > 0)
            / nullif(count(*) FILTER (WHERE in_impact), 0) AS PP_cited_full,
        count(*) FILTER (WHERE in_impact AND top10) AS P_top10_full,
        100.0 * count(*) FILTER (WHERE in_impact AND top10)
            / nullif(count(*) FILTER (WHERE in_impact), 0) AS PP_top10_full,
        count(*) FILTER (WHERE in_impact AND top1) AS P_top1_full,
        100.0 * count(*) FILTER (WHERE in_impact AND top1)
            / nullif(count(*) FILTER (WHERE in_impact), 0) AS PP_top1_full,
        count(*) FILTER (WHERE in_impact AND pct >= 0.999 AND citations >= 1) AS P_hot_full,
        100.0 * count(*) FILTER (WHERE in_impact AND pct >= 0.999 AND citations >= 1)
            / nullif(count(*) FILTER (WHERE in_impact), 0) AS PP_hot_full,
        sum(pct) FILTER (WHERE in_impact AND pct IS NOT NULL)
            / nullif(count(*) FILTER (WHERE in_impact AND pct IS NOT NULL), 0) AS percentile_full,
        1 - sum(pct) FILTER (WHERE in_impact AND pct IS NOT NULL)
            / nullif(count(*) FILTER (WHERE in_impact AND pct IS NOT NULL), 0) AS percentile_incites_full,

        sum(citations * w_impact) FILTER (WHERE in_impact AND w_impact IS NOT NULL) AS TCS_frac,
        sum(citations * w_impact) FILTER (WHERE in_impact AND w_impact IS NOT NULL)
            / nullif(sum(w_impact) FILTER (WHERE in_impact AND w_impact IS NOT NULL), 0) AS MCS_frac,
        sum(ncs * w_impact) FILTER (WHERE in_impact AND w_impact IS NOT NULL)
            / nullif(sum(w_impact) FILTER (WHERE in_impact AND w_impact IS NOT NULL), 0) AS MNCS_frac,
        100.0 * sum(w_impact) FILTER (WHERE in_impact AND w_impact IS NOT NULL AND citations > 0)
            / nullif(sum(w_impact) FILTER (WHERE in_impact AND w_impact IS NOT NULL), 0) AS PP_cited_frac,
        sum(w_impact) FILTER (WHERE in_impact AND w_impact IS NOT NULL AND top10) AS P_top10_frac,
        100.0 * sum(w_impact) FILTER (WHERE in_impact AND w_impact IS NOT NULL AND top10)
            / nullif(sum(w_impact) FILTER (WHERE in_impact AND w_impact IS NOT NULL), 0) AS PP_top10_frac,
        sum(w_impact) FILTER (WHERE in_impact AND w_impact IS NOT NULL AND top1) AS P_top1_frac,
        100.0 * sum(w_impact) FILTER (WHERE in_impact AND w_impact IS NOT NULL AND top1)
            / nullif(sum(w_impact) FILTER (WHERE in_impact AND w_impact IS NOT NULL), 0) AS PP_top1_frac,
        sum(w_impact) FILTER (WHERE in_impact AND w_impact IS NOT NULL AND pct >= 0.999 AND citations >= 1) AS P_hot_frac,
        100.0 * sum(w_impact) FILTER (WHERE in_impact AND w_impact IS NOT NULL AND pct >= 0.999 AND citations >= 1)
            / nullif(sum(w_impact) FILTER (WHERE in_impact AND w_impact IS NOT NULL), 0) AS PP_hot_frac,
        sum(pct * w_impact) FILTER (WHERE in_impact AND w_impact IS NOT NULL AND pct IS NOT NULL)
            / nullif(sum(w_impact) FILTER (WHERE in_impact AND w_impact IS NOT NULL AND pct IS NOT NULL), 0) AS percentile_frac,
        1 - sum(pct * w_impact) FILTER (WHERE in_impact AND w_impact IS NOT NULL AND pct IS NOT NULL)
            / nullif(sum(w_impact) FILTER (WHERE in_impact AND w_impact IS NOT NULL AND pct IS NOT NULL), 0) AS percentile_incites_frac,

        count(*) FILTER (WHERE is_international) AS P_international_full,
        100.0 * count(*) FILTER (WHERE is_international) / nullif(count(*), 0) AS PP_international_full,
        count(*) FILTER (WHERE is_domestic) AS P_domestic_full,
        100.0 * count(*) FILTER (WHERE is_domestic) / nullif(count(*), 0) AS PP_domestic_full,
        count(*) FILTER (WHERE has_industry) AS P_industry_full,
        100.0 * count(*) FILTER (WHERE has_industry) / nullif(count(*), 0) AS PP_industry_full,
        count(*) FILTER (WHERE is_single) AS P_single_institution_full,
        100.0 * count(*) FILTER (WHERE is_single) / nullif(count(*), 0) AS PP_single_institution_full,

        sum(w_frac) FILTER (WHERE is_international AND w_frac IS NOT NULL) AS P_international_frac,
        100.0 * sum(w_frac) FILTER (WHERE is_international AND w_frac IS NOT NULL)
            / nullif(sum(w_frac) FILTER (WHERE w_frac IS NOT NULL), 0) AS PP_international_frac,
        sum(w_frac) FILTER (WHERE is_domestic AND w_frac IS NOT NULL) AS P_domestic_frac,
        100.0 * sum(w_frac) FILTER (WHERE is_domestic AND w_frac IS NOT NULL)
            / nullif(sum(w_frac) FILTER (WHERE w_frac IS NOT NULL), 0) AS PP_domestic_frac,
        sum(w_frac) FILTER (WHERE has_industry AND w_frac IS NOT NULL) AS P_industry_frac,
        100.0 * sum(w_frac) FILTER (WHERE has_industry AND w_frac IS NOT NULL)
            / nullif(sum(w_frac) FILTER (WHERE w_frac IS NOT NULL), 0) AS PP_industry_frac,
        sum(w_frac) FILTER (WHERE is_single AND w_frac IS NOT NULL) AS P_single_institution_frac,
        100.0 * sum(w_frac) FILTER (WHERE is_single AND w_frac IS NOT NULL)
            / nullif(sum(w_frac) FILTER (WHERE w_frac IS NOT NULL), 0) AS PP_single_institution_frac,

        sum(oa_gold) AS P_oa_gold_full,
        100.0 * sum(oa_gold) / nullif(count(*), 0) AS PP_oa_gold_full,
        sum(oa_hybrid) AS P_oa_hybrid_full,
        100.0 * sum(oa_hybrid) / nullif(count(*), 0) AS PP_oa_hybrid_full,
        sum(oa_bronze) AS P_oa_bronze_full,
        100.0 * sum(oa_bronze) / nullif(count(*), 0) AS PP_oa_bronze_full,
        sum(oa_green) AS P_oa_green_full,
        100.0 * sum(oa_green) / nullif(count(*), 0) AS PP_oa_green_full,
        sum(oa_closed) AS P_oa_closed_full,
        100.0 * sum(oa_closed) / nullif(count(*), 0) AS PP_oa_closed_full,

        sum(oa_gold * w_frac) FILTER (WHERE w_frac IS NOT NULL) AS P_oa_gold_frac,
        100.0 * sum(oa_gold * w_frac) FILTER (WHERE w_frac IS NOT NULL)
            / nullif(sum(w_frac) FILTER (WHERE w_frac IS NOT NULL), 0) AS PP_oa_gold_frac,
        sum(oa_hybrid * w_frac) FILTER (WHERE w_frac IS NOT NULL) AS P_oa_hybrid_frac,
        100.0 * sum(oa_hybrid * w_frac) FILTER (WHERE w_frac IS NOT NULL)
            / nullif(sum(w_frac) FILTER (WHERE w_frac IS NOT NULL), 0) AS PP_oa_hybrid_frac,
        sum(oa_bronze * w_frac) FILTER (WHERE w_frac IS NOT NULL) AS P_oa_bronze_frac,
        100.0 * sum(oa_bronze * w_frac) FILTER (WHERE w_frac IS NOT NULL)
            / nullif(sum(w_frac) FILTER (WHERE w_frac IS NOT NULL), 0) AS PP_oa_bronze_frac,
        sum(oa_green * w_frac) FILTER (WHERE w_frac IS NOT NULL) AS P_oa_green_frac,
        100.0 * sum(oa_green * w_frac) FILTER (WHERE w_frac IS NOT NULL)
            / nullif(sum(w_frac) FILTER (WHERE w_frac IS NOT NULL), 0) AS PP_oa_green_frac,
        sum(oa_closed * w_frac) FILTER (WHERE w_frac IS NOT NULL) AS P_oa_closed_frac,
        100.0 * sum(oa_closed * w_frac) FILTER (WHERE w_frac IS NOT NULL)
            / nullif(sum(w_frac) FILTER (WHERE w_frac IS NOT NULL), 0) AS PP_oa_closed_frac
        ${location_cols}
    FROM weights
    ${group_by}
),
h AS (
    SELECT
        ${group_select}
        max(CASE WHEN citations >= rk THEN rk END) AS h_index
    FROM (
        SELECT
            ${group_select}
            coalesce(citations, 0) AS citations,
            row_number() OVER (${over}) AS rk
        FROM weights
        WHERE in_impact
    ) ranked
    ${group_by_h}
),
exp AS (
    SELECT
        ${group_select_w}
        sum(y.mcs_full) FILTER (WHERE w.in_impact)
            / nullif(count(*) FILTER (WHERE w.in_impact), 0) AS exp_full,
        sum(y.mcs_frac * w.w_impact) FILTER (WHERE w.in_impact AND w.w_impact IS NOT NULL)
            / nullif(sum(w.w_impact) FILTER (WHERE w.in_impact AND w.w_impact IS NOT NULL), 0) AS exp_frac
    FROM weights w
    LEFT JOIN (
        SELECT publication_year,
               tcs_full * 1.0 / nullif(n_full, 0) AS mcs_full,
               tcs_w_frac / nullif(w_frac, 0) AS mcs_frac
        FROM world_year
    ) y ON y.publication_year = w.publication_year
    ${group_by_w}
)
SELECT
    ${group_select_a}
    a.P_all,
    a.P_scored,
    a.TCS_full, a.MCS_full, a.MNCS_full, a.PP_cited_full,
    a.P_top10_full, a.PP_top10_full, a.P_top1_full, a.PP_top1_full,
    a.P_hot_full, a.PP_hot_full, a.percentile_full, a.percentile_incites_full,
    a.TCS_frac, a.MCS_frac, a.MNCS_frac, a.PP_cited_frac,
    a.P_top10_frac, a.PP_top10_frac, a.P_top1_frac, a.PP_top1_frac,
    a.P_hot_frac, a.PP_hot_frac, a.percentile_frac, a.percentile_incites_frac,
    CASE WHEN a.P_scored > 0 THEN coalesce(h.h_index, 0) ELSE NULL END AS h_index,
    a.MCS_full / nullif(e.exp_full, 0) AS IRW_full,
    a.MCS_frac / nullif(e.exp_frac, 0) AS IRW_frac,
    a.P_international_full, a.PP_international_full,
    a.P_domestic_full, a.PP_domestic_full,
    a.P_industry_full, a.PP_industry_full,
    a.P_single_institution_full, a.PP_single_institution_full,
    a.P_international_frac, a.PP_international_frac,
    a.P_domestic_frac, a.PP_domestic_frac,
    a.P_industry_frac, a.PP_industry_frac,
    a.P_single_institution_frac, a.PP_single_institution_frac,
    a.P_oa_gold_full, a.PP_oa_gold_full,
    a.P_oa_hybrid_full, a.PP_oa_hybrid_full,
    a.P_oa_bronze_full, a.PP_oa_bronze_full,
    a.P_oa_green_full, a.PP_oa_green_full,
    a.P_oa_closed_full, a.PP_oa_closed_full,
    a.P_oa_gold_frac, a.PP_oa_gold_frac,
    a.P_oa_hybrid_frac, a.PP_oa_hybrid_frac,
    a.P_oa_bronze_frac, a.PP_oa_bronze_frac,
    a.P_oa_green_frac, a.PP_oa_green_frac,
    a.P_oa_closed_frac, a.PP_oa_closed_frac
    ${location_outer}
FROM agg a
LEFT JOIN h ON ${join_h}
LEFT JOIN exp e ON ${join_e}
${order}
