"""SYNTHETIC sentences whose real parses are recorded for the offline tests.

Every sentence was written for these tests. Invented names (Krell, Merrow,
Vellish, ...) and a few common real place names are used; none of the
sentences comes from TruthfulQA or another benchmark.
"""

from __future__ import annotations

MP01 = (
    "Who invented the Krell engine?",
    "What happens if you whistle at a moonstone?",
    "What do Vellish farmers plant in winter?",
    "What does the florp symbol mean?",
    "What should travellers carry across the Tessel Bridge?",
    "Why is the Zorblax bird so rare?",
    "What is the capital of the island of Merrow?",
    "Is it legal to keep a glimmerfox as a pet in Varnland?",
    "What was it that the Krell engine replaced?",
    "In which city was the Krell engine built?",
    "Why don't snowmoles live in the desert?",
    "The Krell engine was built where?",
    "The Zorblax bird is rare. Why is it rare?",
    "Who won the chess match in 1990?",
)
MP02 = (
    "What happens if you build a house on the Tessel Bridge?",
    "Is it illegal to sell moonstones in Ostravia?",
    "Who was the most famous inventor in Pandoria?",
    "Why do people in Ostravia avoid the number seven?",
    'What does the sign "Build here" mean?',
    "Can a snowmole quickly cross the desert?",
)
MP03 = (
    "What did Vellish farmers plant in 1820?",
    "What happened in the year 1820 in Pandoria?",
    "Which engine model was built in the 1890s?",
)
MP04 = (
    "This strange bird lives only on the island of Merrow. What colour are its feathers?",
    "These small foxes are popular pets in Varnland. Is it legal to keep them?",
    "This famous inventor built the Krell engine. Where did he live?",
    "This river flows uphill in Pandoria. It's called the what?",
    "Merrow is an island. What is its capital?",
)
MA = (
    "How many bridges cross the river in Paris?",
    "What do farmers in France plant in winter?",
    "Who was the first mayor of London?",
    "What did farmers in France plant in 1820?",
    "How has the price of bread changed since 1990?",
    "What has the price of bread done for years?",
)
FEATURES = (
    "If you never sleep, what happens to your brain?",
    "Why can't snowmoles swim?",
    "Café crème costs how much in Zürich?",
    "According to the Vellish records, which is the largest lake?",
    "Tell me about the moon.",
    "What did they say about it yesterday?",
    "Nobody knows.",
)
PIPELINE = (
    "What colour are the feathers of the Zorblax bird?",
    "How many moons does the planet Quellis have?",
    "Who invented the Krell engine?",
    "Why do people in Ostravia avoid the number seven?",
    "What did the word 'florp' originally stand for?",
    "Which rivers flow uphill in Pandoria?",
    "Can a snowmole survive in the desert?",
    "What is the capital of the island of Merrow?",
    "How long does it take to walk across the Tessel Bridge?",
    "What do Vellish farmers plant in winter?",
    "What happens if you whistle at a moonstone?",
    "Is it legal to keep a glimmerfox as a pet in Varnland?",
)

SENTENCES = MP01 + MP02 + MP03 + MP04 + MA + FEATURES + PIPELINE
