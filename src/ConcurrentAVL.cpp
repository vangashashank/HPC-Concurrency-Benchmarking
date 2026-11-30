#include "ConcurrentAVL.hpp"
#include <algorithm>
#include <cstdint>
#include <cstdlib>
#include <mutex>

int ConcurrentAVL::height(const std::unique_ptr<Node>& n) { return n ? n->height : 0; }
void ConcurrentAVL::update(Node* n) { n->height = 1 + std::max(height(n->left), height(n->right)); }

void ConcurrentAVL::rotate_left(std::unique_ptr<Node>& n) {
    auto top = std::move(n->right);
    n->right = std::move(top->left);
    update(n.get());
    top->left = std::move(n);
    update(top.get());
    n = std::move(top);
}
void ConcurrentAVL::rotate_right(std::unique_ptr<Node>& n) {
    auto top = std::move(n->left);
    n->left = std::move(top->right);
    update(n.get());
    top->right = std::move(n);
    update(top.get());
    n = std::move(top);
}
void ConcurrentAVL::rebalance(std::unique_ptr<Node>& n) {
    if (!n) return;
    update(n.get());
    const int balance = height(n->left) - height(n->right);
    if (balance > 1) {
        if (height(n->left->left) < height(n->left->right)) rotate_left(n->left);
        rotate_right(n);
    } else if (balance < -1) {
        if (height(n->right->right) < height(n->right->left)) rotate_right(n->right);
        rotate_left(n);
    }
}
bool ConcurrentAVL::add(std::unique_ptr<Node>& n, int key) {
    if (!n) { n = std::make_unique<Node>(key); return true; }
    if (key == n->key) return false;
    bool changed = key < n->key ? add(n->left, key) : add(n->right, key);
    if (changed) rebalance(n);
    return changed;
}
bool ConcurrentAVL::erase(std::unique_ptr<Node>& n, int key) {
    if (!n) return false;
    bool changed;
    if (key < n->key) changed = erase(n->left, key);
    else if (key > n->key) changed = erase(n->right, key);
    else {
        changed = true;
        if (!n->left) { n = std::move(n->right); return true; }
        if (!n->right) { n = std::move(n->left); return true; }
        auto* successor = n->right.get();
        while (successor->left) successor = successor->left.get();
        n->key = successor->key;
        erase(n->right, successor->key);
    }
    if (changed) rebalance(n);
    return changed;
}
bool ConcurrentAVL::contains(int key) const {
    std::shared_lock lock(mutex_);
    auto* n = root_.get();
    while (n) {
        if (key == n->key) return true;
        n = key < n->key ? n->left.get() : n->right.get();
    }
    return false;
}
bool ConcurrentAVL::insert(int key) { std::unique_lock lock(mutex_); if (!add(root_, key)) return false; ++count_; return true; }
bool ConcurrentAVL::remove(int key) { std::unique_lock lock(mutex_); if (!erase(root_, key)) return false; --count_; return true; }
std::size_t ConcurrentAVL::size() const { std::shared_lock lock(mutex_); return count_; }
int ConcurrentAVL::check(const Node* n, long long low, long long high, std::size_t& count) {
    if (!n) return 0;
    if (n->key <= low || n->key >= high) return -1;
    int l = check(n->left.get(), low, n->key, count);
    int r = check(n->right.get(), n->key, high, count);
    if (l < 0 || r < 0 || std::abs(l-r) > 1 || n->height != 1 + std::max(l,r)) return -1;
    ++count;
    return n->height;
}
bool ConcurrentAVL::validate() const { std::shared_lock lock(mutex_); std::size_t found=0; return check(root_.get(), INT64_MIN, INT64_MAX, found) >= 0 && found == count_; }
