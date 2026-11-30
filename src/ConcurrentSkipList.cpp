#include "ConcurrentSkipList.hpp"
#include <algorithm>
#include <array>
#include <limits>
#include <mutex>
#include <unordered_set>

std::uint64_t ConcurrentSkipList::random_word() {
    std::uint64_t z = (state_ += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}
int ConcurrentSkipList::random_level() {
    auto bits = random_word();
    int level = 1;
    while (level < max_level_ && (bits & 1U)) { ++level; bits >>= 1; }
    return level;
}
ConcurrentSkipList::~ConcurrentSkipList() {
    auto* n = head_.next[0];
    while (n) { auto* next = n->next[0]; delete n; n = next; }
}
bool ConcurrentSkipList::contains(int key) const {
    std::shared_lock lock(mutex_);
    const Node* cur = &head_;
    for (int level = levels_-1; level >= 0; --level)
        while (cur->next[level] && cur->next[level]->key < key) cur = cur->next[level];
    cur = cur->next[0];
    return cur && cur->key == key;
}
bool ConcurrentSkipList::insert(int key) {
    std::unique_lock lock(mutex_);
    std::array<Node*, max_level_> prev{};
    Node* cur = &head_;
    for (int level = levels_-1; level >= 0; --level) {
        while (cur->next[level] && cur->next[level]->key < key) cur = cur->next[level];
        prev[level] = cur;
    }
    if (cur->next[0] && cur->next[0]->key == key) return false;
    const int level = random_level();
    auto* node = new Node(key, level);
    for (int i = levels_; i < level; ++i) prev[i] = &head_;
    levels_ = std::max(levels_, level);
    for (int i = 0; i < level; ++i) {
        node->next[i] = prev[i]->next[i];
        prev[i]->next[i] = node;
    }
    ++count_;
    return true;
}
bool ConcurrentSkipList::remove(int key) {
    std::unique_lock lock(mutex_);
    std::array<Node*, max_level_> prev{};
    Node* cur = &head_;
    for (int level = levels_-1; level >= 0; --level) {
        while (cur->next[level] && cur->next[level]->key < key) cur = cur->next[level];
        prev[level] = cur;
    }
    Node* target = cur->next[0];
    if (!target || target->key != key) return false;
    for (std::size_t i = 0; i < target->next.size(); ++i) prev[i]->next[i] = target->next[i];
    delete target;
    --count_;
    while (levels_ > 1 && !head_.next[levels_-1]) --levels_;
    return true;
}
std::size_t ConcurrentSkipList::size() const { std::shared_lock lock(mutex_); return count_; }
bool ConcurrentSkipList::validate() const {
    std::shared_lock lock(mutex_);
    if (levels_ < 1 || levels_ > max_level_ || (levels_ > 1 && !head_.next[levels_-1])) return false;
    std::unordered_set<const Node*> base;
    long long previous = std::numeric_limits<long long>::min();
    for (auto* n = head_.next[0]; n; n = n->next[0]) {
        if (n->key <= previous || n->next.empty() || n->next.size() > max_level_) return false;
        if (!base.insert(n).second) return false;
        previous = n->key;
    }
    if (base.size() != count_) return false;
    for (int level = 1; level < max_level_; ++level) {
        if (level >= levels_ && head_.next[level]) return false;
        previous = std::numeric_limits<long long>::min();
        for (auto* n = head_.next[level]; n; n = n->next[level]) {
            if (!base.contains(n) || n->next.size() <= static_cast<std::size_t>(level) || n->key <= previous) return false;
            previous = n->key;
        }
    }
    return true;
}
