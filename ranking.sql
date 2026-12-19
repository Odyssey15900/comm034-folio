SELECT term, sum(occurrences) AS frequency
FROM ranks WHERE kind = ?
GROUP BY term ORDER BY frequency DESC, term LIMIT 10;
