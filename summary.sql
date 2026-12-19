SELECT count(*) AS files, coalesce(sum(words), 0) AS words,
       coalesce(sum(sentences), 0) AS sentences,
       round(sum(words) / nullif(sum(sentences), 0), 2) AS mean
FROM files;
