#include "ConcurrentTreap.hpp"
#include <mutex>

std::uint64_t ConcurrentTreap::next_priority() {
    std::uint64_t z = (state_ += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}
void ConcurrentTreap::rotate_left(std::unique_ptr<Node>& n) {
    auto top = std::move(n->right);
    n->right = std::move(top->left);
    top->left = std::move(n);
    n = std::move(top);
}
void ConcurrentTreap::rotate_right(std::unique_ptr<Node>& n) {
    auto top = std::move(n->left);
    n->left = std::move(top->right);
    top->right = std::move(n);
    n = std::move(top);
}
bool ConcurrentTreap::add(std::unique_ptr<Node>& n, int key) {
    if (!n) { n = std::make_unique<Node>(key, next_priority()); return true; }
    if (n->key == key) return false;
    bool changed;
    if (key < n->key) {
        changed = add(n->left, key);
        if (changed && n->left->priority < n->priority) rotate_right(n);
    } else {
        changed = add(n->right, key);
        if (changed && n->right->priority < n->priority) rotate_left(n);
    }
    return changed;
}
bool ConcurrentTreap::erase(std::unique_ptr<Node>& n, int key) {
    if (!n) return false;
    if (key < n->key) return erase(n->left, key);
    if (key > n->key) return erase(n->right, key);
    if (!n->left) { n = std::move(n->right); return true; }
    if (!n->right) { n = std::move(n->left); return true; }
    if (n->left->priority < n->right->priority) {
        rotate_right(n);
        return erase(n->right, key);
    }
    rotate_left(n);
    return erase(n->left, key);
}
bool ConcurrentTreap::contains(int key) const {
    std::shared_lock lock(mutex_);
    auto* n = root_.get();
    while (n) {
        if (key == n->key) return true;
        n = key < n->key ? n->left.get() : n->right.get();
    }
    return false;
}
bool ConcurrentTreap::insert(int key) { std::unique_lock lock(mutex_); if (!add(root_, key)) return false; ++count_; return true; }
bool ConcurrentTreap::remove(int key) { std::unique_lock lock(mutex_); if (!erase(root_, key)) return false; --count_; return true; }
std::size_t ConcurrentTreap::size() const { std::shared_lock lock(mutex_); return count_; }
bool ConcurrentTreap::check(const Node* n, long long low, long long high, std::uint64_t parent_priority, std::size_t& count) {
    if (!n) return true;
    if (n->key <= low || n->key >= high || n->priority < parent_priority) return false;
    ++count;
    return check(n->left.get(), low, n->key, n->priority, count) && check(n->right.get(), n->key, high, n->priority, count);
}
bool ConcurrentTreap::validate() const { std::shared_lock lock(mutex_); std::size_t found=0; return check(root_.get(), INT64_MIN, INT64_MAX, 0, found) && found == count_; }
