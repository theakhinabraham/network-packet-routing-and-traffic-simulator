from netsim.data_structures.linked_list import LinkedList


def build(*values):
    ll = LinkedList()
    for v in values:
        ll.append(v)
    return ll


def test_append_and_prepend():
    ll = build(2, 3)
    ll.prepend(1)
    ll.append(4)
    assert ll.to_list() == [1, 2, 3, 4]
    assert ll.first() == 1 and ll.last() == 4


def test_search():
    ll = build("P1", "P2", "P3")
    assert ll.search(lambda v: v == "P2") == "P2"
    assert ll.search(lambda v: v == "P9") is None
    value, index, visited = ll.search_with_index(lambda v: v == "P3")
    assert (value, index, visited) == ("P3", 2, 3)
    value, index, visited = ll.search_with_index(lambda v: v == "nope")
    assert (value, index, visited) == (None, -1, 3)


def test_remove_head_middle_tail():
    ll = build(1, 2, 3, 4)
    assert ll.remove(lambda v: v == 1) == 1          # head
    assert ll.remove(lambda v: v == 3) == 3          # middle
    assert ll.remove(lambda v: v == 4) == 4          # tail
    assert ll.to_list() == [2]
    assert ll.first() == 2 and ll.last() == 2
    assert ll.remove(lambda v: v == 99) is None


def test_empty_list():
    ll = LinkedList()
    assert ll.is_empty() and ll.size() == 0
    assert ll.first() is None and ll.last() is None
    assert ll.remove_first() is None and ll.remove_last() is None
    assert ll.to_list() == []


def test_traversal_order_and_early_stop():
    ll = build("a", "b", "c", "d")
    seen = []
    ll.traverse(lambda v, i: seen.append((i, v)))
    assert seen == [(0, "a"), (1, "b"), (2, "c"), (3, "d")]
    stopped = []
    ll.traverse(lambda v, i: stopped.append(v) or (False if v == "b" else None))
    assert stopped == ["a", "b"]
    back = []
    ll.traverse_reverse(lambda v, i: back.append(v))
    assert back == ["d", "c", "b", "a"]


def test_size_and_clear():
    ll = build(1, 2, 3)
    assert ll.size() == 3
    ll.remove_first()
    ll.remove_last()
    assert ll.size() == 1
    ll.clear()
    assert ll.size() == 0 and ll.to_list() == []


def test_prev_links_are_consistent():
    ll = build(1, 2, 3)
    ll.remove(lambda v: v == 2)
    head = ll.head_node()
    assert head.next.value == 3 and head.next.prev is head
    assert ll.to_list_reverse() == [3, 1]


def test_filter_and_remove_all():
    ll = build(1, 2, 3, 4, 5, 6)
    assert ll.filter(lambda v: v > 3).to_list() == [4, 5, 6]
    assert ll.remove_all(lambda v: v % 2) == 3
    assert ll.to_list() == [2, 4, 6]
