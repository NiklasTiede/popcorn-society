-- Tiny deterministic catalog for isolated browser checks. Keep existing edits.
insert into movie (id, imdb_id, tmdb_id, movie_type, primary_title, original_title,
                   adult, start_year, runtime_minutes, movie_genre, imdb_rating,
                   imdb_rating_count, description)
values
    (2872718, 'tt2872718', 242582, 'MOVIE', 'Nightcrawler', 'Nightcrawler',
     false, 2014, 117, 16409, 7.8, 528339, 'A driven freelancer enters the world of crime journalism.'),
    (3235888, 'tt3235888', 270303, 'MOVIE', 'It Follows', 'It Follows',
     false, 2014, 100, 15, 6.8, 293479, 'A young woman is followed by an unknown supernatural force.')
on conflict do nothing;
