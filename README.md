# Repository Coverage

[Full report](https://htmlpreview.github.io/?https://github.com/andgineer/goodreads-export/blob/python-coverage-comment-action-data/htmlcov/index.html)

| Name                                        |    Stmts |     Miss |   Cover |   Missing |
|-------------------------------------------- | -------: | -------: | ------: | --------: |
| src/goodreads\_export/author\_file.py       |       43 |        7 |     84% |     80-86 |
| src/goodreads\_export/authored\_file.py     |       15 |        0 |    100% |           |
| src/goodreads\_export/automation.py         |      216 |       26 |     88% |41-47, 93, 137-138, 140-143, 148, 166-167, 175, 298-300, 304-308 |
| src/goodreads\_export/book\_file.py         |       61 |        1 |     98% |       100 |
| src/goodreads\_export/browser.py            |      255 |       49 |     81% |61, 107, 109-110, 127, 137, 145-158, 166-167, 180-183, 186-187, 201, 203, 210-211, 238, 256, 260, 269, 276-284, 290-293, 329-339, 353, 436, 439 |
| src/goodreads\_export/clean\_file\_name.py  |        5 |        0 |    100% |           |
| src/goodreads\_export/data\_file.py         |       61 |        6 |     90% |42, 46, 77, 126-130 |
| src/goodreads\_export/goodreads\_book.py    |       38 |        0 |    100% |           |
| src/goodreads\_export/library.py            |      173 |       10 |     94% |27, 262-264, 266-269, 295, 303, 324-326 |
| src/goodreads\_export/log.py                |       65 |        7 |     89% |96-99, 110, 122, 129 |
| src/goodreads\_export/main.py               |      322 |       32 |     90% |143, 145, 182-183, 193, 244-245, 252, 399, 406, 423, 433, 455-460, 546-549, 583-585, 716, 729-730, 733, 743-744, 782 |
| src/goodreads\_export/scheduled\_import.py  |      219 |       11 |     95% |51, 55, 57, 59, 105, 128, 132, 216, 233, 246, 278 |
| src/goodreads\_export/series\_file.py       |       36 |        4 |     89% | 47, 74-80 |
| src/goodreads\_export/stat.py               |       15 |        0 |    100% |           |
| src/goodreads\_export/template\_metadata.py |       46 |        8 |     83% |     80-98 |
| src/goodreads\_export/templates.py          |      107 |        8 |     93% |142-143, 165, 217, 237, 256, 262, 269 |
| src/goodreads\_export/version.py            |        1 |        0 |    100% |           |
| **TOTAL**                                   | **1678** |  **169** | **90%** |           |


## Setup coverage badge

Below are examples of the badges you can use in your main branch `README` file.

### Direct image

[![Coverage badge](https://raw.githubusercontent.com/andgineer/goodreads-export/python-coverage-comment-action-data/badge.svg)](https://htmlpreview.github.io/?https://github.com/andgineer/goodreads-export/blob/python-coverage-comment-action-data/htmlcov/index.html)

This is the one to use if your repository is private or if you don't want to customize anything.

### [Shields.io](https://shields.io) Json Endpoint

[![Coverage badge](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/andgineer/goodreads-export/python-coverage-comment-action-data/endpoint.json)](https://htmlpreview.github.io/?https://github.com/andgineer/goodreads-export/blob/python-coverage-comment-action-data/htmlcov/index.html)

Using this one will allow you to [customize](https://shields.io/endpoint) the look of your badge.
It won't work with private repositories. It won't be refreshed more than once per five minutes.

### [Shields.io](https://shields.io) Dynamic Badge

[![Coverage badge](https://img.shields.io/badge/dynamic/json?color=brightgreen&label=coverage&query=%24.message&url=https%3A%2F%2Fraw.githubusercontent.com%2Fandgineer%2Fgoodreads-export%2Fpython-coverage-comment-action-data%2Fendpoint.json)](https://htmlpreview.github.io/?https://github.com/andgineer/goodreads-export/blob/python-coverage-comment-action-data/htmlcov/index.html)

This one will always be the same color. It won't work for private repos. I'm not even sure why we included it.

## What is that?

This branch is part of the
[python-coverage-comment-action](https://github.com/marketplace/actions/python-coverage-comment)
GitHub Action. All the files in this branch are automatically generated and may be
overwritten at any moment.