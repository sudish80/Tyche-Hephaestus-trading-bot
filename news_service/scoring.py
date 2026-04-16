def score_sentiment(youtube_sentiment, web_sentiment, mention_volume):
    weights = {'POSITIVE': 1, 'NEGATIVE': -1, 'NEUTRAL': 0}
    score = (
        weights.get(youtube_sentiment.upper(), 0) * 0.5 +
        weights.get(web_sentiment.upper(), 0) * 0.4 +
        mention_volume * 0.1
    )
    return score
