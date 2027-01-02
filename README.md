# Repository Coverage

[Full report](https://htmlpreview.github.io/?https://github.com/andgineer/goodreads-export/blob/python-coverage-comment-action-data/htmlcov/index.html)

| Name                                        |    Stmts |     Miss |   Cover |   Missing |
|-------------------------------------------- | -------: | -------: | ------: | --------: |
| src/goodreads\_export/author\_file.py       |       43 |        7 |     84% |     80-86 |
| src/goodreads\_export/authored\_file.py     |       15 |        0 |    100% |           |
| src/goodreads\_export/automation.py         |      235 |       22 |     91% |54-57, 165-166, 168-171, 176, 194-195, 203, 326-328, 332-336 |
| src/goodreads\_export/book\_file.py         |       66 |        1 |     98% |       116 |
| src/goodreads\_export/browser.py            |      296 |       54 |     82% |67, 84-85, 136, 138-139, 156, 166, 173, 177-190, 198-199, 212-215, 218-219, 233, 235, 242-243, 270, 288, 292, 301, 308-316, 322-325, 339-340, 364-374, 388, 508, 511 |
| src/goodreads\_export/clean\_file\_name.py  |        5 |        0 |    100% |           |
| src/goodreads\_export/data\_file.py         |       61 |        6 |     90% |42, 46, 77, 126-130 |
| src/goodreads\_export/goodreads\_book.py    |       38 |        0 |    100% |           |
| src/goodreads\_export/library.py            |      222 |        7 |     97% |344-346, 348-351, 384, 407 |
| src/goodreads\_export/log.py                |       65 |        7 |     89% |99-102, 113, 125, 132 |
| src/goodreads\_export/main.py               |      342 |       28 |     92% |154, 156, 193-194, 204, 255-256, 263, 410, 417, 436, 446, 471-476, 602-604, 741, 754-755, 758, 768-769, 829 |
| src/goodreads\_export/scheduled\_import.py  |      255 |       11 |     96% |57, 61, 63, 65, 118, 141, 145, 230, 247, 260, 292 |
| src/goodreads\_export/series\_file.py       |       36 |        4 |     89% | 47, 74-80 |
| src/goodreads\_export/stat.py               |       16 |        0 |    100% |           |
| src/goodreads\_export/template\_metadata.py |       46 |        8 |     83% |     80-98 |
| src/goodreads\_export/templates.py          |      107 |        8 |     93% |142-143, 165, 217, 237, 256, 262, 269 |
| src/goodreads\_export/version.py            |       37 |        0 |    100% |           |
| **TOTAL**                                   | **1885** |  **163** | **91%** |           |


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